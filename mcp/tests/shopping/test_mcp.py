"""MCP contracts, provider boundaries and real stdio with synthetic local state."""
import asyncio
from datetime import timedelta
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src/marketplace_mcp/_runtime'))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp_server import create_server
from mcp_service import MarketplaceService, envelope


class ServiceTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.calls = []

        async def runner(method, params):
            self.calls.append((method, params))
            return envelope(method, {'status': 'ok'})

        self.service = MarketplaceService('ozon', self.root / 'ozon', runner=runner)

    async def test_each_remote_read_is_scoped(self):
        for method in ('search', 'cart.list', 'orders.list', 'session.status', 'session.forget'):
            await self.service.call(method, {'query': 'part'} if method == 'search' else {})
            self.assertEqual(self.calls[-1][1]['providers'], ['ozon'])

    async def test_foreign_product_order_and_cart_are_rejected_before_runner(self):
        for method, params in [('product', {'ref': 'aliexpress:1:2'}),
                               ('orders.get', {'ref': 'aliexpress:order:1'}),
                               ('search', {'query': 'part', 'providers': ['aliexpress']}),
                               ('cart.apply', {'items': [{'ref': 'aliexpress:1:2'}]})]:
            with self.subTest(method=method), self.assertRaisesRegex(ValueError, 'provider_scope_mismatch'):
                await self.service.call(method, params)
        self.assertEqual(self.calls, [])

    async def test_foreign_enrichment_url_is_rejected(self):
        snapshot = {'orders': [{'provider': 'ozon', 'shipments': [{'items': [{'url': 'https://aliexpress.ru/item/1.html'}]}]}]}
        with self.assertRaisesRegex(ValueError, 'provider_scope_mismatch'):
            await self.service.call('orders.enrich', documents={'input': snapshot})
        self.assertEqual(self.calls, [])

    async def test_offline_compare_accepts_inline_cross_provider_data(self):
        products = [{'ref': 'ozon:1'}, {'ref': 'aliexpress:1:2'}]
        async def runner(method, params):
            import json
            self.assertEqual(json.loads(Path(params['input']).read_text())['products'], products)
            self.assertEqual(Path(params['input']).stat().st_mode & 0o777, 0o600)
            self.calls.append(params['input'])
            return envelope(method, {'status': 'ok'})
        self.service.runner = runner
        await self.service.call('compare', documents={'input': {'products': products}})
        self.assertFalse(Path(self.calls[-1]).exists())

    async def test_operation_ids_are_stable_but_distinct_between_servers(self):
        params = {'ref': 'ozon:1', 'quantity': 1, 'max_unit_price': '100', 'operation_id': 'same-plan'}
        await self.service.call('cart.set', params)
        first = self.calls[-1][1]['operation_id']
        await self.service.call('cart.set', params)
        self.assertEqual(first, self.calls[-1][1]['operation_id'])
        ali = MarketplaceService('aliexpress', self.root / 'ali', runner=self.service.runner)
        await ali.call('cart.set', {**params, 'ref': 'aliexpress:1:2'})
        self.assertNotEqual(first, self.calls[-1][1]['operation_id'])

    async def test_other_provider_handoff_cannot_be_cancelled(self):
        from common import write_private
        identifier = '11111111-1111-4111-8111-111111111111'
        doc = self.root / 'handoff.json'
        write_private(doc, {'providers': ['aliexpress'], 'token': 'SYNTHETIC_PRIVATE'})
        with patch('accounts.descriptor', return_value=doc), self.assertRaisesRegex(ValueError, 'provider_scope_mismatch'):
            await self.service.call('session.login.cancel', {'handoff_id': identifier})
        self.assertEqual(self.calls, [])

    async def test_alert_state_is_provider_owned(self):
        await self.service.call('orders.ack', {'fingerprints': ['a' * 64]})
        self.assertEqual(self.calls[-1][1]['state'], str(self.root / 'ozon/alerts.json'))

    async def test_artifacts_survive_restart_and_reject_arbitrary_paths(self):
        from PIL import Image
        async def runner(method, params):
            path = Path(params['path']) / 'tile.png'
            Image.new('RGB', (2, 2), 'red').save(path)
            return envelope(method, {'status': 'ok', 'evidence': {'tiles': [{'path': str(path)}]}})
        self.service.runner = runner
        response = await self.service.call('images', {'ref': 'ozon:1'}, artifact=True)
        artifact = response['data']['artifacts'][0]
        restarted = MarketplaceService('ozon', self.root / 'ozon')
        data, mime = restarted.image(artifact['artifact_id'])
        self.assertEqual(mime, 'image/png')
        self.assertTrue(data)
        for identifier in ('../../etc/passwd', 'aliexpress:' + 'a' * 32):
            with self.assertRaises(ValueError):
                restarted.image(identifier)

    async def test_timeout_marks_cart_uncertain_and_reaps_worker(self):
        worker = self.root / 'mcp_worker.py'
        worker.write_text('import time\ntime.sleep(60)\n')
        self.service.timeout = 0.1
        with patch('mcp_service.ROOT', self.root):
            response = await self.service._run('cart.set', {})
        self.assertFalse(response['ok'])
        self.assertTrue(response['data']['requires_cart_read'])
        self.assertEqual(response['status'], 'timeout')

    async def test_tool_surface_and_annotations(self):
        ozon = {tool.name: tool for tool in await create_server('ozon', self.service).list_tools()}
        ali = {tool.name: tool for tool in await create_server('aliexpress').list_tools()}
        self.assertIn('pickup_code', ozon)
        self.assertNotIn('pickup_code', ali)
        self.assertTrue(ozon['cart_apply'].annotations.destructiveHint)
        self.assertFalse(ozon['cart_apply'].annotations.readOnlyHint)
        self.assertTrue(ozon['cart_apply'].annotations.idempotentHint)
        self.assertTrue(ozon['search'].annotations.readOnlyHint)
        self.assertNotIn('providers', ozon['search'].inputSchema['properties'])
        self.assertNotIn('path', ozon['images'].inputSchema['properties'])
        self.assertNotIn('state', ozon['orders_ack'].inputSchema['properties'])
        self.assertEqual(set(self.service.capabilities()['data']['tools']), set(ozon))


class StdioTests(unittest.IsolatedAsyncioTestCase):
    async def test_both_entrypoints_initialize_and_call_real_workers(self):
        async def check(provider, root):
            params = StdioServerParameters(command=sys.executable, args=['-m', 'marketplace_mcp', provider],
                     env=dict(os.environ, XDG_STATE_HOME=str(root), PYTHONDONTWRITEBYTECODE='1'))
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=10)) as session:
                    initialized = await session.initialize()
                    self.assertEqual(initialized.serverInfo.name, provider)
                    tools = {tool.name for tool in (await session.list_tools()).tools}
                    self.assertEqual('pickup_code' in tools, provider == 'ozon')
                    cap = await session.call_tool('capabilities', {})
                    self.assertEqual(cap.structuredContent['data']['provider'], provider)
                    parsed = await session.call_tool('parse_measurements', {'attributes': [{'name': 'Вес, г', 'value': '100'}]})
                    self.assertFalse(parsed.isError)
                    self.assertEqual(parsed.structuredContent['data']['weights'][0]['kg'], 0.1)
                    status = await session.call_tool('session_status', {})
                    self.assertFalse(status.isError)
                    self.assertEqual([x['provider'] for x in status.structuredContent['data']['sessions']], [provider])
                    foreign = 'aliexpress:1:2' if provider == 'ozon' else 'ozon:1'
                    rejected = await session.call_tool('product', {'ref': foreign})
                    self.assertTrue(rejected.isError)
                    invalid = await session.call_tool('cart_set', {'ref': foreign, 'quantity': True,
                                   'max_unit_price': '100', 'operation_id': 'invalid'})
                    self.assertTrue(invalid.isError)
                    invalid_snapshot = await session.call_tool('orders_enrich', {'snapshot': {'orders': [{'provider': 'foreign'}]}})
                    self.assertTrue(invalid_snapshot.isError)
        with tempfile.TemporaryDirectory() as temporary:
            await asyncio.gather(*(check(provider, Path(temporary) / provider) for provider in ('ozon', 'aliexpress')))


class LoginIsolationTests(unittest.TestCase):
    def test_another_sites_open_handoff_is_not_contacted_or_reused(self):
        import accounts
        from common import read_json, write_private
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'login').mkdir(mode=0o700)
            write_private(root / 'login/existing.json', {'status': 'ready', 'deadline': time.time() + 300,
                          'providers': ['aliexpress'], 'handoff_id': 'synthetic', 'expires_at': 'synthetic'})

            def started(command, **kwargs):
                path = root / 'login' / (command[-1] + '.json')
                doc = read_json(path)
                write_private(path, {**doc, 'status': 'ready', 'url': 'http://127.0.0.1/synthetic'})

            with (patch.object(accounts, 'state_root', return_value=root),
                  patch.object(accounts, 'runtime_python', return_value=sys.executable),
                  patch.object(accounts, 'call_handoff') as contact,
                  patch.object(accounts.subprocess, 'Popen', side_effect=started)):
                response = accounts.start({'providers': ['ozon']})
            self.assertEqual(response['providers'], ['ozon'])
            contact.assert_not_called()

    def test_overlapping_combined_handoff_is_not_reassigned(self):
        import accounts
        from common import write_private
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'login').mkdir(mode=0o700)
            write_private(root / 'login/existing.json', {'status': 'ready', 'deadline': time.time() + 300,
                          'providers': ['ozon', 'aliexpress']})
            with (patch.object(accounts, 'state_root', return_value=root),
                  patch.object(accounts, 'runtime_python', return_value=sys.executable),
                  patch.object(accounts.subprocess, 'Popen') as spawn,
                  self.assertRaisesRegex(ValueError, 'login_handoff_busy')):
                accounts.start({'providers': ['ozon']})
            spawn.assert_not_called()


if __name__ == '__main__':
    unittest.main()
