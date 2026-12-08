# Marketplace Skills and MCP

Agent skills and executable marketplace integrations are separate deliverables in
this repository. `skills/` contains shopping, account, order and styling workflows.
`mcp/` is an independently installable Python package with two stdio MCP servers,
`ozon` and `aliexpress`, backed by one shared library.

## Install the skills

```bash
python3 scripts/install.py
```

This copies skills only. Use `--skills marketplace-shopping marketplace-accounts
marketplace-orders` to select the marketplace workflows, `--dest` to choose another
skill directory, and `--replace` to replace installed copies with recoverable
backups. Accounts/orders include shopping's shared API/access documentation.
Installing skills does not install Python dependencies, configure MCP or log in.

Alternatively use `$skill-installer` with repository `bavadim/marketplace-agent-skills`
and paths `skills/marketplace-shopping`, `skills/marketplace-accounts`, and
`skills/marketplace-orders`. Include marketplace-shopping for the shared references.
Each skill has its own MIT license and agent metadata, including MCP dependencies.

| Skill | Purpose |
|---|---|
| [marketplace-shopping](skills/marketplace-shopping/SKILL.md) | Compare exact products/variants, price and delivery; fill authorized carts |
| [marketplace-accounts](skills/marketplace-accounts/SKILL.md) | Connect each marketplace through its private local login page |
| [marketplace-orders](skills/marketplace-orders/SKILL.md) | Combine shipments, purchased quantities, delivery dates and pickup deadlines |
| [wardrobe-stylist](skills/wardrobe-stylist/SKILL.md) | Find coordinated outfits and create personal try-on renders |
| [captcha-assist](skills/captcha-assist/SKILL.md) | Complete an observed supported visual challenge |

## Install the MCP package

See [mcp/README.md](mcp/README.md) for standalone installation and generic MCP host
configuration. The package does not import or require any skill directory.
Linux, Python 3.11+ and Chromium are required for live marketplace operations.

```bash
python3 -m venv ~/.local/share/marketplace-mcp/venv
~/.local/share/marketplace-mcp/venv/bin/python -m pip install ./mcp
python3 scripts/configure_mcp.py
```

The config helper adds two commands of the form `python -m marketplace_mcp ozon`
with separate provider scopes. It preserves unrelated Codex settings, backs up the
original config and refuses conflicting server entries. `--config` and `--python`
select another host config/interpreter. Existing entries from the earlier skill-
bundled implementation must be replaced with the module commands shown in the
MCP README; the helper will not overwrite a conflicting configuration silently.
Reload the host's MCP connections after setup.

Standalone wardrobe helpers additionally need their documented HTML/image/browser
libraries. Normal marketplace operations go through the two MCP servers. The
styling helper's legacy read-only marketplace adapter can use the installed MCP
package without importing another skill's files.

## Accounts and private state

Each server exposes session_status/session_validate and independent login_start/
login_status/login_finish/login_cancel tools. Saved metadata does not establish a
live login. Give the user the exact private local handoff URL for each site that
needs login, then verify on the same server after completion. Two links can be
open at once. Passwords and SMS codes stay on the site page, never in chat.

Existing state under `${XDG_STATE_HOME:-~/.local/state}/marketplace-accounts`,
`ozon-bom`, `aliexpress-bom` and `marketplace-shopping` is reused. Snap Chromium
profiles can live under `~/snap/chromium/common/marketplace-accounts/`.
MARKETPLACE_BROWSER_ROOT and MARKETPLACE_CHROMIUM_BINARY override the private
profile root and browser executable. Installing the package does not connect
accounts or change proxy/router settings.

Local .runtime/.secrets folders, account snapshots, cookies, profiles, pickup-code
images, personal photos and generated artifacts are excluded from installation
payloads and Git. No live account material belongs in a package or pull request.

## Development and validation

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/validate.py
.venv/bin/python scripts/check.py
.venv/bin/python -m build --no-isolation mcp
.venv/bin/python scripts/check_package.py --wheel mcp/dist/marketplace_mcp-0.1.0-py3-none-any.whl
```

The MCP dependency manifest is mcp/pyproject.toml; requirements.txt adds development
checks. Validation covers both deliverables, including metadata, links, source
syntax and obvious secret patterns. The skill installer copies only skills/.
Offline suites use synthetic data, exercise actual stdio MCP processes and never
change real carts. The wheel check installs the built artifact in a temporary
location and runs both servers outside the checkout.

Optional native browser checks also use temporary profiles and synthetic pages:

```bash
MARKETPLACE_BROWSER_SMOKE=1 .venv/bin/python -m unittest discover -s mcp/tests/accounts -p test_native.py -v
```

For configured servers, `scripts/smoke_mcp.py` checks the protocol and local session
metadata. `--live` adds actual login/cart reads; `--query 'USB cable'` adds search
and a product read. It reports private-access failures separately from protocol
success, and never modifies a cart.

## Coverage and license

Shopping stops before checkout/payment. Cart writes retain exact-SKU checks,
price caps, stable operation IDs and durable journals. Cross-site writes are not
atomic. Ozon supports grouped/split shipments and daily numeric pickup-card
images; hidden order contents can still require adapter repair. AliExpress
shipment details remain partial and pickup-code export is unavailable. Unknown
costs, dates, stock and measurements stay unknown.

[MIT](LICENSE). Product media and account state are runtime inputs, not repository
assets. External dependencies retain their own licenses.
