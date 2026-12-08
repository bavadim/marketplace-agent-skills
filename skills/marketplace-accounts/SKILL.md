---
name: marketplace-accounts
description: Connect or renew Ozon and AliExpress accounts through their separate MCP servers. Check saved logins and use each provider's private local login page backed by owned headless Chromium; reuse existing sessions.
---

# Marketplace accounts

## Interface

Use the **`ozon` and `aliexpress` MCP servers**. Both expose `session_status`,
`session_validate`, `session_refresh`, `login_start`, `login_status`, `login_finish`,
`login_cancel` and `session_forget`. Each server handles only its own account.
For both sites, use both servers and keep their handoff IDs/links separate.
Missing tools require restoring the MCP connection; see
[shared access](../marketplace-shopping/references/access.md).

## Connect accounts

1. Call `session_status` for requested sites, defaulting to both. Saved metadata
   does not prove a current login; call `session_validate`. Preserve each provider's
   result. Network/challenge failures do not prove an expired login.
2. For missing/unverified login, reuse a desktop profile only when the user has
   authorized that source: call the affected server's `session_refresh(profile=...)`
   then `session_validate`. Do not reimport working accounts. Otherwise call its
   `login_start`. Return the exact private `handoff_url` as a clickable link.
   If both accounts need login, return both links with provider labels. They
   control separate owned headless profiles; an ordinary marketplace tab's login
   does not automatically connect them. No desktop browser window is attached.
3. Ask the user to finish login on the local page and report completion. Passwords,
   phone numbers, SMS codes, cookies and tokens stay out of chat. Do not capture
   login screenshots or inspect entered credentials through agent tools.
4. After the user's completion, call `login_finish` on the same server with that
   provider's handoff ID. Success requires observed signed-in state. Cookie count
   or HTTP 200 is insufficient. Report the actual blocker on failure and resume
   the original shopping/orders task after verified login.

Normal reads reuse owned provider profiles. `session_refresh` without `profile`
checks that profile; it does not import desktop cookies. `login_cancel` closes
only its handoff. `session_forget` deletes that provider's local access only when
requested and does not revoke the server-side session.

## Access failures

Both sites use native headless Chromium with Patchright. Networking is separate
from account connection. `session_busy` means another operation holds that profile;
wait or finish/cancel its handoff, never remove the lock.

Each handoff is loopback-only, authenticated and expires after 30 minutes by
default. Its private link works on the machine running the MCP. A remote executor
needs an explicitly configured local tunnel or another supported handoff; do not
publish the login server. A visible challenge can be completed in that page.

Read [api.md](references/api.md) for lifecycle and storage details. Offline tests
do not establish that a real account is currently signed in.
