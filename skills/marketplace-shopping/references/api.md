# Marketplace MCP API

Two independent stdio servers, `ozon` and `aliexpress`, share one implementation.
Discover their tools by server name. Every online operation is fixed to its server's
provider; refs, cart rows, order snapshots and login handoffs cannot cross sites.

## Tools and input

| Tool | Main arguments | Notes |
|---|---|---|
| `capabilities` | none | Provider's supported operations and coverage |
| `search` | `query` or `queries`, `limit` | Up to 8 queries; limit 1–100 |
| `product` | `ref`, `variant_limit`, `quantity`, `city` | Variants 0–24; quantity counts sale packs |
| `quote` | `ref`, `city`, `quantity` | Observed price/delivery, no checkout selection |
| `images` | `ref`, `limit` | 1–32; returns evidence plus private artifact IDs |
| `image` | `artifact_id` | Returns native MCP image content; no arbitrary paths |
| `review_product` | `product`, `observations` | Inline observed product and evidenced technical judgment |
| `compare_offers` | `products`, `quantity`, `unit`, `budget`, `deadline`, `policy` | Shared offline calculation; reviewed offers may come from both sites |
| `cart_list` | none | This site's cart and completeness |
| `cart_apply` | `items`, `operation_id`, `mode` | 1–20 rows; ensure or set |
| `cart_set` | `ref`, `quantity`, `max_unit_price`, `operation_id`, optional expected fields | Absolute sale-pack quantity; zero removes |
| `cart_remove` | `ref`, `operation_id`, `expected_quantity` | Exact variant only |
| `orders_list` | `active_only`, `max_orders`, `max_pages` | Orders 1–100, pages 1–20 |
| `orders_get` | `ref` | Fullness remains explicit |
| `orders_schedule` | optional `snapshot`, `days`, `date`, `warn_days`, bounds | Without snapshot refreshes this site; dates in Europe/Moscow |
| `orders_enrich` | `snapshot`, `max_products`, `include_images` | 1–30 products; preserves original snapshot date |
| `orders_ack` | `fingerprints` | Acknowledge only after successful notification delivery |
| `pickup_code` | `ref` | Ozon only; actual daily numeric receipt image |
| `parse_measurements` | `attributes`, optional `source_url` | Offline product/package parsing |
| Account tools | See [account API](../../marketplace-accounts/references/api.md) | Each server owns its provider and handoffs |

Ordinary tool inputs use inline JSON, not filesystem paths. Money caps/budgets are
decimal strings such as `"1000.50"`. For cart plans each item contains `ref`,
`quantity`, `max_unit_price`, optional `expected_quantity` and `expected_options`.
Images, temporary documents, journals and alert state are managed by the server.

All JSON tool results use `{schema_version:2, method, ok, status, observed_at, data}`.
The same object appears in MCP structuredContent and text content. `ok=true` includes
useful partial data; check `status`, `complete`, `warnings`, `sources` and
`requires_cart_read`. Failed operations set MCP `isError`; missing facts remain null.
`image` returns native image content. Credentials and numeric receipt values never
appear in ordinary JSON. Private artifact paths are local to the MCP machine.

## Product model

- Identity: ref, provider, product_id, variant_id, url, title, observed_at, stage,
  variant_verified. Refs are opaque; use the exact returned variant ref.
- Money: price.unit/currency/reference/conditional. Unit price counts one sale pack,
  not one physical part. Unknown values are null.
- Delivery: earliest/latest ISO dates, cost/currency, destination, sale-pack quantity,
  method, verified, source_text and status. Unknown delivery cost is not zero.
- Seller: name/id/url and rating `{value,scale,count}`. Product rating is separate.
  Preserve percentage ratings with scale 100.
- Options map labels to arrays of displayed values. `variants` lists selectable refs;
  `variant_products` contains actually read alternatives; variants_complete concerns
  only the bounded traversal.
- Evidence: specifications, description, images, evidence, optional image_evidence,
  review, warnings, availability and stock.

## Review and comparison

Pass the `data.product` object from product/quote to `review_product`. The
`observations` object describes technical judgment, never replacement price/SKU:

```json
{
  "ref":"EXACT_VARIANT_REF",
  "complete":true,
  "compatible":true,
  "pack_size":5,
  "unit":"pcs",
  "package_contents":["5 matching parts"],
  "facts":{"thread":"M6 x 1.0","material":"steel"},
  "evidence":[{"source":"OBSERVED_URL_OR_ARTIFACT_ID","text":"Actual displayed marking for this variant","reviewed":true}],
  "unresolved":[]
}
```

Include an evidence ID where available. complete=true requires inspection of the
required facts and kit contents. A seller image supports a seller claim rather
than an independent measurement. Explained price outliers use price_explained=true
with evidence. The returned reviewed product can go directly into compare_offers.

Comparison computes ceil(required quantity / pack_size) and totals only when
shipping quantity/currency/cost match. Missing required facts, stale observations,
stock shortages, budget/deadline violations and unexplained current-price outliers
cannot win. Policy keys: fast_delivery_premium=0.20, high_price_factor=10,
max_age_hours=12, optional min_seller_rating_5. Median outlier detection needs at
least three independent sellers and compares physical-unit prices of compatible
variants. Conditional/reference prices never replace ordinary current prices.

Results include recommended, decision, cheapest_verified, fastest_verified,
balanced_verified, offers and comparison_complete. best_verified selects the
earliest upper delivery date within the premium above the cheapest verified total.
Incomplete comparison produces offer_choices. Re-quote if computed pack count
differs from the quote's quantity.

## Cart writes

Mutations require a stable operation_id. The durable journal binds it to the exact
plan and reconciles interrupted writes. Each server namespaces the ID by provider.
cart_apply defaults to ensure, preserving larger counts; set applies exact counts.
Duplicate refs are rejected. Price/options and other cart rows are checked.

After an uncertain write, refresh cart_list before further writes. The two servers
are independent and cross-site plans are not atomic. Checkout/payment and automatic
rollback are not exposed.

## Orders and artifacts

Each provider's result contains nested orders and flattened items. Flat rows keep
provider/order/shipment identity, status, expected dates, address, pickup deadline,
contents, completeness and missing fields. Unresolved orders remain rows. With both
sites combine their item lists for presentation while preserving source statuses.

orders_schedule can consume the whole provider result or its data object inline;
orders_enrich accepts the same snapshot. They reject mixed-provider snapshots.
Server-owned acknowledgement files suppress delivered alerts. Never acknowledge
merely because a list was built. Receipt images include validity metadata and need
refreshing just before forwarding. AliExpress shipment/detail coverage remains
partial and its receipt export is unavailable.

Images returns `data.artifacts` entries with artifact_id, local path and MIME type.
Call the same server's image tool with the chosen ID. IDs survive server restart;
foreign IDs and arbitrary file paths are rejected. Product images and receipt
artifacts stay in private per-provider storage.

## Maintenance

The shared runtime belongs to the independently installable marketplace-mcp
package, under mcp/src/marketplace_mcp in the repository. Neither MCP imports a
skill directory. Skills contain workflow instructions and tool dependencies.
The JSON CLI remains available as marketplace-cli for compatibility and adapter
repair. MCP operations use isolated workers with bounded timeouts and cancellation
cleanup. Cart timeouts require a fresh cart read.
