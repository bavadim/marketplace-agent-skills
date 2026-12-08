---
name: marketplace-orders
description: Read Ozon and AliExpress orders through their separate MCP servers, including purchased products, quantities, shipment status and delivery dates. Reconcile purchases with inventory or prepare delivery and pickup lists, filtering relevance per item.
---

# Marketplace orders

## Interface

Use the **`ozon` and `aliexpress` MCP servers**: `orders_list`, `orders_get`,
`orders_schedule`, `orders_enrich`, `orders_ack` and `capabilities`.
Only Ozon exposes `pickup_code`; both expose `image` for returned image artifacts.
Use each returned ref/snapshot on its originating server. Tool inputs are inline
JSON and alert state is server-owned. Restore a missing MCP connection using
[the access instructions](../marketplace-shopping/references/access.md).

Use `marketplace-accounts` for setup/renewal. Existing saved provider profiles are
reused. Connecting accounts does not change networking.

## Workflow

1. **Refresh sources.** For a general marketplace request call `orders_list` on
   both servers. If the user names one site, read that site only. For past purchases
   use `active_only=false`. Limits bound coverage; a failed source is not an empty
   account. Preserve each provider's status, completeness and observation date.
2. **Combine shipments.** Merge the returned `data.items` lists for presentation.
   Show items/quantity, status, expected dates or storage deadline, address and
   order link. One order can have received, ready and travelling shipments.
   Unresolved orders remain incomplete rows. Keep provider IDs separate.
3. **Build a day/week list.** Call `orders_schedule(days=1|7)` on each requested
   server. Without `snapshot` it refreshes that source; with its returned snapshot
   it calculates offline. Combine the two schedules by address/date. Ranges are
   uncertainty windows, not repeated deliveries. Refresh stale data before an
   actionable reminder.
4. **Enrich measurements when requested.** Pass a provider's snapshot inline to
   its `orders_enrich`. It reads each unique product once and returns a
   `measurement_review_queue`; `include_images=true` returns image artifacts.
   Distinguish product from package measurements and current listing claims
   from the purchased kit. Keep units, provenance and uncertainty.
5. **Export a pickup card when requested.** Call Ozon's `pickup_code(ref)`, then
   `image(artifact_id)` to view its actual private image. It is a daily numeric
   receipt card, not a barcode. Refresh immediately before forwarding. Send only
   to an explicitly chosen recipient/channel. Receipt values never belong in
   normal order lists. AliExpress has no pickup-code tool.

## Already ordered / inventory reconciliation

For Ozon order contents or inventory, read [ozon-orders.md](references/ozon-orders.md).
Read every relevant order item before updating inventory. Check split shipments
and hidden products; use `orders_get` to inspect details. A partial adapter result
does not prove a full/empty order. Report missing data and repair the adapter
through the maintained runtime when a concrete defect prevents completion.

Classify relevance per item: one order may mix unrelated purchases. Preserve
user exclusions and resolve only remaining ambiguity. Match exact SKU/variant,
pack size, quantity and provenance. Repeated imports must not double-count.
Ordered/paid and received are separate states. Preserve the requested inventory
format; updating SQLite/FreeCAD does not imply creating CSV files.

## Alerts and coverage

`orders_schedule` returns ready pickups and approaching/expired storage alerts.
An inclusive deadline is still valid on that day; an expired deadline does not
prove a return. Unknown deadlines remain unknown. Server-owned state suppresses
acknowledged alerts. After successful notification delivery call each originating
server's `orders_ack` with its fingerprints. Building a list does not acknowledge
delivery. Ordinary alerts repeat on state/deadline change; urgent ones can recur
the following day.

For requested automatic monitoring use the app automation tool with the user's
schedule/timezone/channel. Refresh both requested sources on each run and notify
only on actionable changes or failures requiring action.

Ozon supports groups/split shipments and numeric receipt export, with known order
completeness gaps described in the linked guide. AliExpress nonempty shipment
details remain partial and need live qualification. Uniform output does not imply
equal provider coverage. Tool models are in the shared [API reference](../marketplace-shopping/references/api.md).
