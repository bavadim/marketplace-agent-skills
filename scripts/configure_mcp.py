"""Register two local stdio servers without changing unrelated Codex settings."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import stat
import tempfile
import tomllib


def configure(config, python):
    config, python = Path(config).absolute(), Path(python).absolute()
    if config.is_symlink():
        raise ValueError('config_symlink_unsupported')
    if not python.is_file():
        raise ValueError('runtime_python_missing')
    original = config.read_text() if config.exists() else ''
    parsed = tomllib.loads(original)
    expected = {}
    for provider in ('ozon', 'aliexpress'):
        expected[provider] = {'command': str(python), 'args': ['-m', 'marketplace_mcp', provider],
                              'startup_timeout_sec': 30, 'tool_timeout_sec': 330}
    additions = []
    for provider, settings in expected.items():
        previous = parsed.get('mcp_servers', {}).get(provider)
        if previous is not None:
            if any(previous.get(k) != v for k, v in settings.items()) or previous.get('enabled') is False:
                raise ValueError('existing_server_configuration_conflict_' + provider)
            continue
        additions.append('\n[mcp_servers.' + provider + ']\n' + '\n'.join(
            key + ' = ' + json.dumps(value, ensure_ascii=False) for key, value in settings.items()) + '\n')
    if not additions:
        return {'ok': True, 'servers': list(expected), 'changed': False, 'backup': None}
    updated = original.rstrip() + '\n' + ''.join(additions)
    after = tomllib.loads(updated)
    for provider in expected:
        after['mcp_servers'].pop(provider)
    before = dict(parsed)
    before['mcp_servers'] = {k: v for k, v in parsed.get('mcp_servers', {}).items() if k not in expected}
    if after != before:
        raise ValueError('unrelated_configuration_changed')
    config.parent.mkdir(parents=True, exist_ok=True)
    backup = None
    if config.exists():
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup = config.with_name(config.name + '.marketplace-backup-' + stamp)
        descriptor = os.open(backup, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(original)
    mode = stat.S_IMODE(config.stat().st_mode) if config.exists() else 0o600
    descriptor, temporary = tempfile.mkstemp(prefix='.marketplace-config-', dir=config.parent)
    try:
        with os.fdopen(descriptor, 'w') as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if config.exists() and config.read_text() != original:
            raise ValueError('configuration_changed_during_installation')
        os.replace(temporary, config)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return {'ok': True, 'servers': list(expected), 'changed': True, 'backup': str(backup) if backup else None}


def main():
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home() / '.local/share')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=home / 'config.toml')
    parser.add_argument('--python', type=Path, default=data / 'marketplace-mcp/venv/bin/python')
    args = parser.parse_args()
    try:
        report = configure(args.config, args.python)
    except (OSError, ValueError):
        report = {'ok': False, 'error': 'MCP configuration failed; check paths and conflicting ozon/aliexpress entries.'}
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report['ok'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
