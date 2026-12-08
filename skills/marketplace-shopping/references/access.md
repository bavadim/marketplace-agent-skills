# MCP connections and provider access

## MCP setup

Use the separate local stdio servers named ozon and aliexpress. Install the
independent marketplace-mcp Python package from the repository's mcp/ directory
and configure the host to launch `python -m marketplace_mcp ozon` and
`python -m marketplace_mcp aliexpress` using that interpreter. Skill installation
only installs workflow instructions and references, never the MCP implementation.

The package's README documents standalone installation and manual host config.
From the repository, scripts/configure_mcp.py registers both module entrypoints,
backs up the config and preserves unrelated settings. The default interpreter is
`${XDG_DATA_HOME:-~/.local/share}/marketplace-mcp/venv/bin/python`; --python selects
another installed environment. A remote executor needs access to its browser state
and local login handoff. Do not silently substitute ad hoc browser code for a
missing MCP connection.

## Sessions

Call the requested server's session_status for metadata, then session_validate for
current login. For missing/unverified login use marketplace-accounts: login_start,
return its exact private handoff_url, and login_finish after the user completes it.
Each site's server owns its profile/handoff. Both sites can have independent
handoffs open at once. Do not request credentials in chat.

session_refresh without profile rechecks owned login. Explicit profile import
requires the user's authorization and only affects that server's site. Preserve
legacy private state paths under ozon-bom, aliexpress-bom and marketplace-accounts;
MCP setup does not copy or reset account state. MCP artifacts/alert state live in
marketplace-shopping/mcp/<provider>/ under the private state root. Exclude local
.runtime/.secrets folders from installation payloads, Git and reports.

## Owned browser and network

Both providers use the same owned persistent **native headless Chromium** runtime with Patchright. DISPLAY/Wayland are removed; desktop Chromium is read only during an explicit legacy import. AliExpress API requests execute inside Chromium with the current profile; parsers and cart reconciliation retain their existing contracts. The launcher inherits the current process group regardless of ISPROXYGO. It starts the native Chromium executable directly and checks browser and NetworkService group membership. The engine serializes calls per provider while allowing independent sites to run concurrently.

A timeout is not proof of DNS failure; session_busy is not proof that login expired. Do not automatically change the router/proxy rules, use the user’s desktop browser, or switch to a visible browser.

Install browser dependencies through the standalone package's pyproject.toml.
The package can use system Chromium or an explicitly configured executable. Its
legacy dedicated-runtime fallback preserves old installations without making the
skill directory a source of executable code.

## Errors

- `login_required`/unverified login: use that server's local login handoff and resume the same task after verification.
- `session_busy`: another process owns the session; wait for it or serialize requests. Do not delete its lock/profile.
- transport/navigation errors: read the stage and actual error code. Only explicit DNS error codes justify a DNS diagnosis.
- challenge/rate/access block: do not repeat identical requests indefinitely. For an actual visible challenge in an authorized task, use captcha-assist and verify access afterward; otherwise return the structured blocker.
- schema/unsupported/partial: retain the good source data and state what is missing. Neither HTTP 200 nor an absent order array proves authenticated emptiness.
- uncertain cart write: read the current cart; reuse the operation ID for reconciliation and preserve other rows.

## Implementations

The factory is `marketplace_mcp/_runtime/providers/factory.py`; the common interface is `providers/base.py`. Provider-specific request mapping is in `providers/ozon.py` and `providers/aliexpress.py`. Tested low-level clients are bundled under `vendors/<provider>/scripts/`. Use these internals only for a concrete access/adapter repair; ordinary shopping and orders use the MCP tools.

Ozon delivery cost/account address can be absent from the current widget. AliExpress validates a quote’s city using observed platform geo codes; it never guesses them from an IP. A requested city that cannot be confirmed stays unverified. The API keeps those gaps visible.
