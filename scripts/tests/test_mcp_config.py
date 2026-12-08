"""Configuration registration preserves unrelated servers and is repeatable."""
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from configure_mcp import configure


class ConfigTests(unittest.TestCase):
    def test_registration_preserves_existing_text_and_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / 'config.toml'
            original = '# Retain this comment\nmodel = "example"\n[mcp_servers.other]\ncommand = "existing"\n'
            config.write_text(original)
            first = configure(config, sys.executable)
            self.assertTrue(config.read_text().startswith(original.rstrip()))
            self.assertEqual(Path(first['backup']).read_text(), original)
            self.assertEqual(Path(first['backup']).stat().st_mode & 0o777, 0o600)
            parsed = tomllib.loads(config.read_text())
            self.assertEqual(parsed['mcp_servers']['other'], {'command': 'existing'})
            for name in ('ozon', 'aliexpress'):
                self.assertEqual(parsed['mcp_servers'][name]['tool_timeout_sec'], 330)
                self.assertEqual(parsed['mcp_servers'][name]['args'], ['-m', 'marketplace_mcp', name])
            second = configure(config, sys.executable)
            self.assertFalse(second['changed'])

    def test_conflicting_server_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config = root / 'config.toml'
            original = '[mcp_servers.ozon]\ncommand = "do-not-replace"\n'
            config.write_text(original)
            with self.assertRaisesRegex(ValueError, 'configuration_conflict'):
                configure(config, sys.executable)
            self.assertEqual(config.read_text(), original)


if __name__ == '__main__':
    unittest.main()
