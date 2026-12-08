"""Check configured marketplace MCPs; optional live reads never change carts."""
import argparse
import asyncio
from datetime import timedelta
import json
import os
from pathlib import Path
import tomllib

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check(provider, settings, live=False, query=None):
    report = {'provider': provider, 'protocol_ok': False}
    parameters = StdioServerParameters(command=settings['command'], args=settings.get('args', []),
                 env=dict(os.environ, **settings.get('env', {})), cwd=settings.get('cwd'))
    try:
        async with stdio_client(parameters) as (read, write):
            async with ClientSession(read, write, read_timeout_seconds=timedelta(seconds=60)) as session:
                initialized = await session.initialize()
                tools = (await session.list_tools()).tools
                report['protocol_ok'] = initialized.serverInfo.name == provider
                report['tool_count'] = len(tools)
                capabilities = await session.call_tool('capabilities', {})
                report['capabilities_ok'] = not capabilities.isError
                saved = await session.call_tool('session_status', {})
                data = (saved.structuredContent or {}).get('data', {})
                report['saved_status'] = [{k: row.get(k) for k in ('provider', 'status', 'authenticated')}
                                          for row in data.get('sessions', [])]
                if live:
                    checked = await session.call_tool('session_validate', {})
                    report['login_status'] = (checked.structuredContent or {}).get('status', 'mcp_error')
                    report['login_checks'] = [{k: row.get(k) for k in ('provider', 'status', 'authenticated')}
                          for row in (checked.structuredContent or {}).get('data', {}).get('sessions', [])]
                    if not checked.isError:
                        cart = await session.call_tool('cart_list', {})
                        report['cart_status'] = (cart.structuredContent or {}).get('status', 'mcp_error')
                        report['cart_complete'] = (cart.structuredContent or {}).get('data', {}).get('complete', False)
                if query:
                    searched = await session.call_tool('search', {'query': query, 'limit': 3})
                    report['search_status'] = (searched.structuredContent or {}).get('status', 'mcp_error')
                    products = (searched.structuredContent or {}).get('data', {}).get('products', [])
                    report['search_count'] = len(products)
                    if products:
                        inspected = await session.call_tool('product', {'ref': products[0]['ref']})
                        report['product_status'] = (inspected.structuredContent or {}).get('status', 'mcp_error')
    except Exception:
        report['error'] = 'mcp_connection_or_call_failed'
    return report


async def run(config, live=False, query=None):
    servers = tomllib.loads(Path(config).read_text()).get('mcp_servers', {})
    reports = await asyncio.gather(*(check(provider, servers[provider], live, query)
                                    for provider in ('ozon', 'aliexpress')))
    report = {'ok': all(r['protocol_ok'] and r.get('capabilities_ok') and 'error' not in r for r in reports),
              'live_requested': live, 'servers': reports}
    if live:
        report['live_ok'] = all(r.get('login_status') == 'ok' and r.get('cart_status') == 'ok' and
                               r.get('cart_complete') is True for r in reports)
    if query:
        report['search_ok'] = all(r.get('search_status') == 'ok' and r.get('search_count', 0) > 0 and
                                 r.get('product_status') in ('ok', 'partial') for r in reports)
    return report


def main():
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=home / 'config.toml')
    parser.add_argument('--live', action='store_true', help='Validate saved logins and read carts, without writing carts')
    parser.add_argument('--query', help='Optional live search query on both sites')
    args = parser.parse_args()
    report = asyncio.run(run(args.config, args.live, args.query))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
