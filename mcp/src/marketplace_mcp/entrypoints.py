"""Installed entrypoints have no dependency on agent skill directories."""
import argparse
from pathlib import Path
import sys


def activate_runtime():
    runtime = str(Path(__file__).with_name('_runtime'))
    if runtime in sys.path:
        sys.path.remove(runtime)
    sys.path.insert(0, runtime)


def serve(provider):
    activate_runtime()
    from mcp_server import main as run
    run(provider)


def ozon():
    serve('ozon')


def aliexpress():
    serve('aliexpress')


def main():
    parser = argparse.ArgumentParser(description='Run one local marketplace MCP server over stdio.')
    parser.add_argument('provider', choices=('ozon', 'aliexpress'))
    args = parser.parse_args()
    serve(args.provider)


def cli(scope=None):
    """Compatibility JSON CLI for maintenance and existing read-only adapters."""
    if scope is None:
        if len(sys.argv) < 2 or sys.argv[1] not in ('shopping', 'orders', 'accounts'):
            raise SystemExit('Usage: marketplace-cli {shopping|orders|accounts} {capabilities|call} ...')
        scope = sys.argv.pop(1)
    activate_runtime()
    from cli import main as run
    raise SystemExit(run(scope))
