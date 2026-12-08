"""Install a wheel in a temporary location and test both servers outside checkout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

CHECK = r'''
import asyncio
from datetime import timedelta
import json,os,sys
from pathlib import Path
import marketplace_mcp
from mcp import ClientSession,StdioServerParameters
from mcp.client.stdio import stdio_client

site = Path(sys.argv[1]).resolve()
package = Path(marketplace_mcp.__file__).resolve().parent
assert package.is_relative_to(site), 'Imported checkout instead of wheel'
for asset in ('mcp_worker.py', 'python.sh', 'login_ui/login.html',
              'login_ui/viewer.js', 'login_ui/viewer.css',
              'vendors/aliexpress/scripts/browser.js'):
    assert (package / '_runtime' / asset).is_file(), asset

async def check(provider):
    command = site / 'bin' / (provider + '-mcp')
    params = StdioServerParameters(command=str(command), env=dict(os.environ))
    async with stdio_client(params) as (read,write):
        async with ClientSession(read,write,read_timeout_seconds=timedelta(seconds=15)) as session:
            initialized = await session.initialize()
            assert initialized.serverInfo.name == provider
            names = {t.name for t in (await session.list_tools()).tools}
            assert ('pickup_code' in names) == (provider == 'ozon')
            response = await session.call_tool('parse_measurements', {'attributes':[{'name':'Вес, г','value':'100'}]})
            assert not response.isError
            assert response.structuredContent['data']['weights'][0]['kg'] == 0.1
            capability = await session.call_tool('capabilities', {})
            assert capability.structuredContent['data']['provider'] == provider
            return {'provider':provider,'tools':len(names)}

async def main():
    servers = await asyncio.gather(check('ozon'),check('aliexpress'))
    print(json.dumps({'ok':True,'servers':servers}))
asyncio.run(main())
'''


def check(wheel):
    wheel = Path(wheel).resolve()
    with zipfile.ZipFile(wheel) as archive:
        for name in archive.namelist():
            parts = Path(name).parts
            if any(part in ('skills', '.secrets', '.runtime', 'profiles', '__pycache__', 'tests') for part in parts):
                raise ValueError('unexpected_private_or_skill_payload')
            if Path(name).name == 'session.json':
                raise ValueError('private_session_payload')
    with tempfile.TemporaryDirectory(prefix='marketplace-wheel-') as temporary:
        root = Path(temporary)
        site = root / 'installed'
        installed = subprocess.run([sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check',
                    '--no-deps', '--no-index', '--target', str(site), str(wheel)],
                    capture_output=True, text=True, timeout=60)
        if installed.returncode:
            raise ValueError('wheel_install_failed')
        env = dict(os.environ, PYTHONPATH=str(site), XDG_STATE_HOME=str(root / 'state'),
                   PYTHONDONTWRITEBYTECODE='1')
        completed = subprocess.run([sys.executable, '-c', CHECK, str(site)], cwd=root, env=env,
                                   capture_output=True, text=True, timeout=60)
        if completed.returncode:
            sys.stderr.write(completed.stderr)
            raise ValueError('installed_wheel_protocol_check_failed')
        return json.loads(completed.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wheel', type=Path, required=True)
    args = parser.parse_args()
    report = check(args.wheel)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
