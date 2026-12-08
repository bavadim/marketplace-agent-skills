---
name: marketplace-shopping
description: Find and compare tools, manufacturing parts and other products across Ozon and AliExpress using their separate MCP servers. Review exact variants and image specifications, compare price and delivery, and fill authorized carts.
---

# Marketplace shopping

## Interface

Use the **`ozon` and `aliexpress` MCP servers**. Discover their tools by server name;
both expose `search`, `product`, `images`, `image`, `quote`, `review_product`,
`compare_offers`, `cart_list`, `cart_apply`, `cart_set`, `cart_remove` and account tools.
Read `capabilities` for provider coverage. Pass returned `ref` values unchanged to
their originating server. Neither server accepts the other's product/order refs.

For a general shopping request search **both marketplaces**, keeping each result's
status and observation date. For a requested single site use only that server.
Calls accept inline JSON; file paths and provider lists are not part of ordinary
tool inputs. If a server is missing, restore its MCP connection using
[access.md](references/access.md); do not silently substitute ad hoc browser code.

Use `marketplace-accounts` for login/renewal. Each server reuses its own saved
headless Chromium profile and returns its own private local login link.

## Workflow

1. **Define the part.** Record purpose, quantity/unit, required fit and kit contents.
   For tools and production parts check dimensions/tolerances, thread/pitch,
   mounting, material, voltage/current and connectors. Use the user's budget,
   destination and deadline; do not invent requirements.
2. **Search both.** Call each server's `search` with `query` or a short `queries`
   array. Search prices are provisional; retain good candidates and source failures.
3. **Inspect exact variants.** Call `product` for shortlisted refs. Inspect
   `variants` and read the required variant's ref even if the default is unsuitable.
   Verify `variant_verified`, options, stock, specifications, kit contents, seller
   rating and product reviews. `variant_limit` bounds additional variant reads.
4. **Read image evidence.** Call `images` when specifications/contents are missing
   or ambiguous, then `image` for the returned artifact IDs. Record the evidence ID
   and actual claim; OCR only aids reading. Check the image belongs to this variant.
5. **Review and quote.** Call `review_product` with the observed `product` object
   and an `observations` object containing the technical judgment and evidence.
   Call `quote` with the exact ref, city and sale-pack quantity:
   `ceil(required physical units / pack_size)`. Preserve unknown delivery facts
   and verify the account destination. A quote does not select checkout shipping.
6. **Compare.** Pass reviewed products from both sites inline to `compare_offers`
   on either server. This shared offline calculation accounts for pack sizes,
   shipping, freshness, budget, deadline and price outliers. The default prefers
   faster confirmed delivery within 20% of the cheapest confirmed total. Change
   policy only for the user's priorities. Refresh/re-review an altered SKU.
7. **Present or fill the cart.** Present `best_verified` with its evidence, or
   2–3 `offer_choices` explaining tradeoffs and gaps. For an authorized cart task,
   partition chosen exact refs by provider and call each server's `cart_apply`
   with price caps. Verify results and return every affected cart link. Stop
   before checkout/payment.

## Cart semantics

`cart_apply` defaults to `mode="ensure"`: preserve a larger existing count and add
missing units. `cart_set` sets an absolute quantity; zero removes the exact variant.
`cart_remove` is its deletion shortcut. Use a stable `operation_id` for each plan
and reuse it after interruption. A changed plan requires a new ID. Each server
namespaces IDs, so the two sites can use the same caller ID independently.

For `requires_cart_read`, refresh that server's `cart_list` before another write.
Other rows must remain intact. Calls across the two servers are not atomic;
report partial success and reconcile the affected site. Do not remove unrelated
items for rollback. Developing/testing is not authorization to alter a real cart.

## Output and references

Show the exact part/kit, sale-pack quantity/price, known total with delivery,
delivery window, seller rating and reason. Separate bank-conditional and reference
prices. Do not claim an overall cheapest/fastest offer with missing comparison
data. Explain current-price outliers before recommending them.

Read [api.md](references/api.md) for tool contracts, review evidence and comparison
policy. Read [access.md](references/access.md) for MCP setup, login, browser,
network or CAPTCHA issues. Existing orders use `marketplace-orders`.
