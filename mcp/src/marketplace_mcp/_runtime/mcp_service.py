"""Provider-scoped shared service for the two MCP processes.

The legacy JSON engine remains usable. MCP accepts inline documents and owns
temporary files, artifacts and alert state instead of exposing arbitrary paths.
"""
import asyncio
import base64
import copy
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import signal
import sys
import tempfile
import uuid

from api import METHODS, SESSION_METHODS, validate
from browser_runtime import private_directory
from common import now, read_json, write_private
from providers.transport import state_root
from schema import identity, order_identity

ROOT = Path(__file__).resolve().parent
SUCCESS = {'ok', 'partial', 'ready', 'starting', 'closed', 'cancelled'}
CART_WRITES = {'cart.apply', 'cart.set', 'cart.remove'}
TOOL_METHODS = {
    'search': 'search', 'product': 'product', 'quote': 'quote', 'images': 'images',
    'review_product': 'review', 'compare_offers': 'compare',
    'cart_list': 'cart.list', 'cart_set': 'cart.set', 'cart_apply': 'cart.apply', 'cart_remove': 'cart.remove',
    'orders_list': 'orders.list', 'orders_get': 'orders.get', 'orders_schedule': 'orders.schedule',
    'orders_enrich': 'orders.enrich', 'orders_ack': 'orders.ack', 'pickup_code': 'orders.code',
    'parse_measurements': 'measurements.parse', 'session_status': 'session.status',
    'session_validate': 'session.validate', 'session_refresh': 'session.refresh',
    'login_start': 'session.login.start', 'login_status': 'session.login.status',
    'login_finish': 'session.login.finish', 'login_cancel': 'session.login.cancel',
    'session_forget': 'session.forget'}


def envelope(method, data):
    status = data.get('status', 'ok')
    return {'schema_version': 2, 'method': method, 'ok': status in SUCCESS,
            'status': status, 'observed_at': data.get('observed_at') or now(), 'data': data}


class MarketplaceService:
    def __init__(self, provider, root=None, runner=None, timeout=300):
        if provider not in ('ozon', 'aliexpress'):
            raise ValueError('invalid_provider')
        self.provider = provider
        self.root = Path(root) if root is not None else state_root() / 'mcp' / provider
        self.runner = runner or self._run
        self.timeout = timeout

    def capabilities(self):
        tools = {name: method for name, method in TOOL_METHODS.items() if self.provider == 'ozon' or name != 'pickup_code'}
        return envelope('capabilities', {
            'status': 'ok', 'provider': self.provider, 'transport': 'stdio',
            'tools': sorted([*tools, 'capabilities', 'image']), 'methods': sorted(tools.values()), 'checkout_supported': False,
            'limitations': (['Delivery cost/address can be unknown.',
                             'Incomplete order contents remain partial.'] if self.provider == 'ozon' else
                            ['Nonempty order/shipment details remain partial and need live qualification.',
                             'Pickup-code export is unavailable.']),
            'comparison': 'compare_offers is offline and can compare reviewed products from both providers.'})

    def _product_ref(self, ref):
        if identity(ref)[0] != self.provider:
            raise ValueError('provider_scope_mismatch')

    def _order_ref(self, ref):
        if order_identity(ref)[0] != self.provider:
            raise ValueError('provider_scope_mismatch')

    def _document(self, document):
        """Reject foreign orders, including URLs used by orders.enrich."""
        if not isinstance(document, dict):
            raise ValueError('invalid_snapshot')
        data = document.get('data', document)
        if not isinstance(data, dict):
            raise ValueError('invalid_snapshot')
        for source in data.get('sources', []):
            if source.get('provider') != self.provider:
                raise ValueError('provider_scope_mismatch')
        for order in data.get('orders', []):
            if order.get('provider', order.get('marketplace')) != self.provider:
                raise ValueError('provider_scope_mismatch')
            if order.get('ref'):
                self._order_ref(order['ref'])
            for shipment in order.get('shipments', []):
                for item in shipment.get('items', []):
                    if item.get('url'):
                        self._product_ref(item['url'])

    def _guard(self, method, params):
        if method not in METHODS:
            raise ValueError('unknown_method')
        if method == 'orders.code' and self.provider != 'ozon':
            raise ValueError('not_supported')
        if 'providers' in params and params['providers'] != [self.provider]:
            raise ValueError('provider_scope_mismatch')
        if 'ref' in params:
            (self._order_ref if method.startswith('orders.') else self._product_ref)(params['ref'])
        for item in params.get('items', []):
            self._product_ref(item['ref'])
        if method.startswith('session.login.') and method != 'session.login.start':
            from accounts import descriptor
            # Validate ownership before any status/finish/cancel interaction.
            doc = read_json(descriptor(params['handoff_id']))
            if doc.get('providers') != [self.provider]:
                raise ValueError('provider_scope_mismatch')

    @staticmethod
    def _scope(method):
        return 'accounts' if method in SESSION_METHODS else 'orders' if method.startswith('orders.') or method == 'measurements.parse' else 'shopping'

    async def call(self, method, params=None, documents=None, artifact=None):
        params = copy.deepcopy(params or {})
        self._guard(method, params)
        if 'providers' in METHODS[method][0] + METHODS[method][1]:
            params['providers'] = [self.provider]
        if method in CART_WRITES:
            operation = params.get('operation_id')
            if not isinstance(operation, str) or not 1 <= len(operation) <= 160:
                raise ValueError('operation_id_required')
            # Two servers can use the same caller operation ID independently.
            params['operation_id'] = hashlib.sha256((self.provider + ':' + operation).encode()).hexdigest()
        if method in ('orders.schedule', 'orders.ack'):
            params['state'] = str(private_directory(self.root) / 'alerts.json')
        if documents:
            if method in ('orders.schedule', 'orders.enrich'):
                self._document(documents['input'])
            elif method == 'review':
                self._product_ref(documents['input'].get('ref'))
            # Offline comparison intentionally accepts reviewed products from both sites.
        output = None
        if artifact:
            output = private_directory(self.root / 'artifacts' / uuid.uuid4().hex)
            params['path' if method in ('images', 'orders.code') else 'images_dir'] = str(output / 'receipt.png') if method == 'orders.code' else str(output)
        with tempfile.TemporaryDirectory(prefix='marketplace-mcp-') as temporary:
            for key, document in (documents or {}).items():
                path = Path(temporary) / (key + '.json')
                write_private(path, document)
                params[key] = str(path)
            validate({'method': method, 'params': params}, self._scope(method))
            result = await self.runner(method, params)
        if output:
            result['data']['artifacts'] = self._artifacts(result.get('data', {}), output)
        return result

    async def _run(self, method, params):
        process = await asyncio.create_subprocess_exec(
            sys.executable, str(ROOT / 'mcp_worker.py'), self._scope(method), 'call', '--request', '-',
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL, start_new_session=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        request = json.dumps({'method': method, 'params': params}, ensure_ascii=False).encode()
        if len(request) >= 1024 * 1024:
            await self._stop(process)
            raise ValueError('input_too_large')
        try:
            stdout, _ = await asyncio.wait_for(process.communicate(request), timeout=self.timeout)
        except asyncio.TimeoutError:
            await self._stop(process)
            return envelope(method, {'status': 'timeout', 'provider': self.provider,
                                     'requires_cart_read': method in CART_WRITES})
        except asyncio.CancelledError:
            await self._stop(process)
            raise
        try:
            result = json.loads(stdout)
            if not isinstance(result, dict) or result.get('method') != method or not isinstance(result.get('data'), dict):
                raise ValueError()
        except (ValueError, TypeError):
            return envelope(method, {'status': 'adapter_error', 'provider': self.provider,
                                     'requires_cart_read': method in CART_WRITES})
        return result

    @staticmethod
    async def _stop(process):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            await asyncio.wait_for(process.wait(), 3)
        except asyncio.TimeoutError:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()

    def _artifacts(self, data, directory):
        """Only expose images generated under this operation's private directory."""
        paths = set()

        def walk(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == 'path' and isinstance(child, str):
                        path = Path(child)
                        if path.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp'):
                            paths.add(path)
                    else:
                        walk(child)
            elif isinstance(value, list):
                for child in value:
                    walk(child)

        walk(data)
        artifacts = []
        for path in sorted(paths):
            if path.is_symlink() or not path.is_file() or not path.resolve().is_relative_to(directory.resolve()):
                continue
            identifier = uuid.uuid4().hex
            write_private(private_directory(self.root / 'artifact-index') / (identifier + '.json'),
                          {'path': str(path.resolve()), 'provider': self.provider})
            artifacts.append({'artifact_id': self.provider + ':' + identifier, 'path': str(path.resolve()),
                              'mime_type': mimetypes.guess_type(path)[0]})
        return artifacts

    def image(self, artifact_id):
        if not isinstance(artifact_id, str) or not re.fullmatch(self.provider + r':[0-9a-f]{32}', artifact_id):
            raise ValueError('invalid_artifact_id')
        record = read_json(self.root / 'artifact-index' / (artifact_id.split(':')[1] + '.json'))
        path = Path(record['path'])
        if record.get('provider') != self.provider or path.is_symlink() or not path.resolve().is_relative_to((self.root / 'artifacts').resolve()):
            raise ValueError('invalid_artifact')
        if path.stat().st_size > 12 * 1024 * 1024:
            raise ValueError('image_too_large')
        return base64.b64encode(path.read_bytes()).decode(), mimetypes.guess_type(path)[0]
