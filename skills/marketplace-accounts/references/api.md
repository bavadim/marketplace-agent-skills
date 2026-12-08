# Account MCP API

Use the account tools on each requested server, `ozon` and `aliexpress`.
No providers parameter is accepted. Each tool returns provider statuses, never site
credentials. Each site's handoff ID must stay on the server that created it.

| Tool | Arguments | Meaning |
|---|---|---|
| `session_status` | none | Saved metadata; no live verification |
| `session_validate` | none | Check actual signed-in state in owned Chromium |
| `session_refresh` | optional `profile` | Recheck owned login; explicit profile imports an authorized desktop session |
| `login_start` | optional `ttl_seconds` | Start/reuse this site's handoff, TTL 60–3600 seconds, default 1800 |
| `login_status` | `handoff_id` | Progress without screenshots/credentials |
| `login_finish` | `handoff_id` | Verify this account and close on success |
| `login_cancel` | `handoff_id` | Close this handoff, retain saved state |
| `session_forget` | none | Delete this site's local saved access only when requested |

Call login_start on sites needing connection, give each exact returned handoff_url
to the user, and after completion call login_finish with the matching handoff_id.
Two independent links can be open at once; a handoff holding one provider's profile
does not hold the other provider's profile. An existing overlapping legacy combined
handoff can cause login_handoff_busy; finish/cancel it before opening a separate one.
Do not silently reassign that combined handoff to a single provider.

If the user authorizes reuse of an already signed-in desktop profile, pass its
explicit path to that server's session_refresh, then session_validate. Do not
reimport a working account. A handoff holding the same profile must be completed
or cancelled first. An ordinary marketplace tab's login and an owned profile's
login are distinct; open the exact returned local link.

session_status is metadata-only. In a live check authenticated=null means
unverified. Preserve network, challenge and schema failures separately from
login_required. A cancelled/expired handoff may leave the account connected;
validate before resuming the shopping/orders task.

Private metadata/handoffs remain under `${XDG_STATE_HOME:-~/.local/state}/marketplace-accounts/`.
Provider snapshots preserve ozon-bom/session.json and aliexpress-bom/session.json
for compatibility. Chromium profiles use private state, or
`~/snap/chromium/common/marketplace-accounts/` for Snap Chromium.
MARKETPLACE_BROWSER_ROOT overrides profile storage; MARKETPLACE_CHROMIUM_BINARY
selects the browser. Directories are user-owned 0700 and JSON state is 0600.

Profiles retain cookies, localStorage and IndexedDB. Legacy credentials are seeded
only on migration or explicit import. Missing session cookies are restored from
the last synchronized snapshot because Chromium can discard them on shutdown.
Cookies, passwords, phone numbers, SMS codes and tokens never enter reports/chat.
Login frames/input events remain in memory and are not written to logs or screenshots.

For setup use the [shared access instructions](../../marketplace-shopping/references/access.md).
