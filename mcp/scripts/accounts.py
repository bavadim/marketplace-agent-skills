#!/usr/bin/env python3
"""Compatibility JSON CLI for accounts; normal workflows use MCP tools."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from marketplace_mcp.entrypoints import cli

if __name__ == '__main__':
    cli('accounts')
