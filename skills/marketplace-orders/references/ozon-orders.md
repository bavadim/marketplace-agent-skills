# Ozon order contents and inventory

Use Ozon MCP orders_list(active_only=false) for purchase history and orders_get
for selected order refs. Respect max_orders/max_pages as bounds, preserve source
coverage, and read every shipment before assigning quantities to inventory.

- A feed tile may represent a shipment or several orders. Match order numbers,
  creation dates and requested contents rather than assuming the first IDs are
  the requested last orders.
- Keep exact SKU/variant, sale-pack count, physical pack size/unit, order link,
  shipment IDs/status and observation time. Sum repeated SKU quantities across
  distinct shipments while avoiding duplicates between list and detail views.
- Compare relevant line quantities with order totals when available. Current
  listing availability and catalog prices do not establish purchased quantities
  or prices. Unknown quantities stay unknown.
- Classify relevance per item. One order can mix project materials with unrelated
  purchases. Preserve explicit user exclusions and ask only about unresolved
  relevance before changing inventory.
- Make repeated imports idempotent by order/SKU/shipment. Reconcile manual purchase
  records because they may describe the same stock. Distinguish ordered/paid from
  received. Preserve the requested inventory format; do not generate CSV implicitly.

## Known completeness gaps

The adapter accepts observed links containing either order or orderNumber, and
unknown item quantities prevent an order being marked complete. Frontend changes
can still hide products behind "Показать ещё N товаров". Embedded data-state JSON
was observed to remain stale after expansion, so rereading the same JSON does not
establish a complete order. A successful response or nonempty items array alone
is not proof that every line was captured.

For a concrete adapter repair, inspect the shared runtime's
order_adapters/ozon_orders.py and the owned Chromium transport. Read the actual
visible shipment containers after expanding their observed controls, with bounded
retries and a progress check. Exclude recommendation sections. Do not infer missing
counts, shipping dates or dimensions. Until completeness is established keep the
result partial and retain unresolved rows. Normal workflows use the MCP tools;
internal browser callbacks are only for repairing an identified adapter defect.

Network/runtime failure is separate from authentication. Reuse the saved session;
do not reset it merely because one environment cannot reach the site. Read the
[shared access guide](../../marketplace-shopping/references/access.md).
