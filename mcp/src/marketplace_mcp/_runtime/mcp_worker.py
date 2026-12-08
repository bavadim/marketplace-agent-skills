#!/usr/bin/env python3
"""Isolate each MCP operation, including its browser children, from the server."""
import sys

if __name__ == '__main__':
    from launcher import launch
    launch()
    from cli import main
    scope = sys.argv.pop(1)
    if scope not in ('shopping', 'orders', 'accounts'):
        raise SystemExit(2)
    raise SystemExit(main(scope))
