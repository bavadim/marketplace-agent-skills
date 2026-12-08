# Marketplace MCP

A standalone Python package providing two separate stdio servers, `ozon-mcp` and
`aliexpress-mcp`. Both share product models, comparison arithmetic, Chromium
runtime, privacy helpers, cart journals and provider adapters. No skill directory
is required to install or run the package.

## Install

From the repository root, with Linux, Python 3.11+ and Chromium available:

```bash
python3 -m venv ~/.local/share/marketplace-mcp/venv
~/.local/share/marketplace-mcp/venv/bin/python -m pip install ./mcp
```

An existing compatible interpreter can also install `./mcp`. When system Chromium
is unavailable, install its browser binary with `python -m patchright install
chromium` using that environment. Dependencies and pinned runtime versions are
owned by pyproject.toml. No PyPI publication is required; local directories,
built wheels and source archives can be installed directly.

Run either entrypoint:

```bash
ozon-mcp
aliexpress-mcp
# Equivalent module commands:
python -m marketplace_mcp ozon
python -m marketplace_mcp aliexpress
```

These are long-lived stdio servers; their stdout is reserved for MCP messages.
Only the chosen site's account, references and cart are accessible through each
server. The offline compare_offers tool can compare reviewed offers from both.

## Configure a host

For Codex, from the checkout run `python3 scripts/configure_mcp.py` after the
standalone install above. `--python` selects a different installed interpreter;
`--config` selects another config file. Existing conflicting entries are refused.
For manual setup, replace `/ABSOLUTE/PATH/venv/bin/python` below with the actual
interpreter containing the package:

```toml
[mcp_servers.ozon]
command = "/ABSOLUTE/PATH/venv/bin/python"
args = ["-m", "marketplace_mcp", "ozon"]
startup_timeout_sec = 30
tool_timeout_sec = 330

[mcp_servers.aliexpress]
command = "/ABSOLUTE/PATH/venv/bin/python"
args = ["-m", "marketplace_mcp", "aliexpress"]
startup_timeout_sec = 30
tool_timeout_sec = 330
```

Other MCP hosts can launch the same command/args over stdio. Skill installation
is independent: the servers can be used without the companion agent workflows.

## Operations and boundaries

Both servers expose typed search, product, quote, image evidence, review,
comparison, cart, order, scheduling and session tools. Read capabilities for the
actual tool list and coverage. Ozon alone exposes pickup_code. Monetary caps are
decimal RUB strings and quantities count sale packs. Cart mutations require a
stable operation_id, exact variant and price cap. After requires_cart_read refresh
the cart before another write. No checkout/payment tool is provided.

Documents are accepted inline. Intermediate files, image artifacts and alert state
are server-owned. Artifact IDs can be viewed through image; arbitrary file paths
and foreign-site refs/handoffs are rejected. Operations run in bounded, cancellable
worker processes; cart journals reconcile an uncertain write instead of adding it
again blindly. Partial data and unknown facts remain explicit.

session_status reads metadata; session_validate verifies current authentication.
For a missing login use login_start, give the returned local handoff_url to the
user, then login_finish on that server after they complete login. Each site has
its own link and profile. Credentials are entered only on the private page.

Provider snapshots and profiles retain existing state locations, including the
legacy ozon-bom/aliexpress-bom names; installing the package does not reset them.
Private MCP artifacts/alerts live under marketplace-shopping/mcp/<provider>/ in
the private state root. Profiles/snapshots must never be included in packages.

## Compatibility and development

The shared library lives in src/marketplace_mcp. Its private _runtime keeps the
existing adapter module layout; subprocesses isolate those internal module names.
`marketplace-cli shopping capabilities` (or `python -m marketplace_mcp.cli`) retains
the JSON boundary for maintenance and existing read-only integrations. Normal
agent workflows use the separate MCP tools.

From the repository root, install requirements.txt and run scripts/validate.py and
scripts/check.py. Build a wheel/sdist with `python -m build mcp`; check a wheel with
scripts/check_package.py. Tests use synthetic data and separate temporary state.
The optional browser smoke tests use real Chromium with synthetic page responses.

[MIT](LICENSE).
