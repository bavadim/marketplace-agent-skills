"""The same typed MCP implementation, instantiated once per marketplace."""
import json
import os
from typing import Annotated, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field, StrictInt

from mcp_service import MarketplaceService

Positive = Annotated[StrictInt, Field(ge=1)]
Nonnegative = Annotated[StrictInt, Field(ge=0)]


class CartItem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ref: str
    quantity: Nonnegative
    max_unit_price: str = Field(description='Maximum ordinary RUB price per sale pack; decimal string.')
    expected_quantity: Nonnegative | None = None
    expected_options: dict[str, str | list[str]] | None = None


def result(document):
    return CallToolResult(content=[TextContent(type='text', text=json.dumps(document, ensure_ascii=False))],
                          structuredContent=document, isError=not document.get('ok', False))


def present(**values):
    return {key: value for key, value in values.items() if value is not None}


def create_server(provider, service=None):
    service = service or MarketplaceService(provider)
    if service.provider != provider:
        raise ValueError('provider_scope_mismatch')
    server = FastMCP(provider, instructions=(
        f'Tools operate only on {provider}. Preserve partial results, unknown values and observed_at. '
        'Use exact variant refs. Cart quantities count sale packs. Reuse an operation_id only for the same plan. '
        'After requires_cart_read refresh cart_list before another write. Login uses a private local handoff; '
        'passwords and SMS codes stay on that page. compare_offers is offline and supports both marketplaces. '
        'Checkout and payment are unavailable.'), log_level='WARNING')

    def tool(read_only=True, destructive=False, idempotent=True, open_world=True):
        return server.tool(annotations=ToolAnnotations(readOnlyHint=read_only, destructiveHint=destructive,
                            idempotentHint=idempotent, openWorldHint=open_world))

    @tool(open_world=False)
    async def capabilities() -> CallToolResult:
        """List this provider's supported operations and actual coverage limitations."""
        return result(service.capabilities())

    @tool()
    async def search(query: str | None = None, queries: list[str] | None = None,
                     limit: Annotated[StrictInt, Field(ge=1, le=100)] = 12) -> CallToolResult:
        """Search this marketplace. Supply query or up to eight queries. Prices need a product check."""
        return result(await service.call('search', present(query=query, queries=queries, limit=limit)))

    @tool()
    async def product(ref: str, variant_limit: Annotated[StrictInt, Field(ge=0, le=24)] = 0,
                      quantity: Positive = 1, city: str | None = None) -> CallToolResult:
        """Read an exact product/SKU, its selectable variants, specifications, seller and price."""
        return result(await service.call('product', present(ref=ref, variant_limit=variant_limit, quantity=quantity, city=city)))

    @tool()
    async def quote(ref: str, city: str, quantity: Positive = 1) -> CallToolResult:
        """Refresh an exact SKU's price/delivery for a city and sale-pack quantity. Unknown cost stays unknown."""
        return result(await service.call('quote', {'ref': ref, 'city': city, 'quantity': quantity}))

    @tool()
    async def images(ref: str, limit: Annotated[StrictInt, Field(ge=1, le=32)] = 12) -> CallToolResult:
        """Prepare product image evidence. Open returned artifact IDs with image and inspect the actual tiles."""
        return result(await service.call('images', {'ref': ref, 'limit': limit}, artifact=True))

    @tool(open_world=False)
    async def image(artifact_id: str) -> CallToolResult:
        """View an image or pickup receipt previously produced by this server. Accepts artifact IDs only."""
        data, mime = service.image(artifact_id)
        return CallToolResult(content=[ImageContent(type='image', data=data, mimeType=mime)])

    @tool(open_world=False)
    async def review_product(product: dict, observations: dict) -> CallToolResult:
        """Attach the agent's evidenced compatibility/pack-size review to an observed product. Inline JSON only."""
        return result(await service.call('review', documents={'input': product, 'observations': observations}))

    @tool(open_world=False)
    async def compare_offers(products: list[dict], quantity: Positive = 1, unit: str = 'pcs',
                             budget: str | None = None, deadline: str | None = None,
                             policy: dict | None = None) -> CallToolResult:
        """Compare reviewed offers from either/both marketplaces offline, accounting for packs, freshness and delivery."""
        return result(await service.call('compare', present(quantity=quantity, unit=unit, budget=budget, deadline=deadline, policy=policy),
                                         documents={'input': {'products': products}}))

    @tool()
    async def cart_list() -> CallToolResult:
        """Read this marketplace's cart, exact refs, sale-pack quantities and completeness."""
        return result(await service.call('cart.list'))

    @tool(read_only=False, destructive=True)
    async def cart_apply(items: Annotated[list[CartItem], Field(min_length=1, max_length=20)],
                         operation_id: str, mode: Literal['ensure', 'set'] = 'ensure') -> CallToolResult:
        """Apply an authorized exact-SKU cart plan. ensure preserves larger existing counts. Reuse the operation ID on retry."""
        return result(await service.call('cart.apply', {'items': [item.model_dump(exclude_none=True) for item in items],
                                                       'operation_id': operation_id, 'mode': mode}))

    @tool(read_only=False, destructive=True)
    async def cart_set(ref: str, quantity: Nonnegative, max_unit_price: str, operation_id: str,
                       expected_quantity: Nonnegative | None = None,
                       expected_options: dict[str, str | list[str]] | None = None) -> CallToolResult:
        """Set an authorized variant's absolute cart quantity; zero removes it. Price caps use RUB per sale pack."""
        return result(await service.call('cart.set', present(ref=ref, quantity=quantity, max_unit_price=max_unit_price,
                           operation_id=operation_id, expected_quantity=expected_quantity, expected_options=expected_options)))

    @tool(read_only=False, destructive=True)
    async def cart_remove(ref: str, operation_id: str, expected_quantity: Nonnegative | None = None) -> CallToolResult:
        """Remove only the authorized exact variant, preserving other cart rows."""
        return result(await service.call('cart.remove', present(ref=ref, operation_id=operation_id, expected_quantity=expected_quantity)))

    @tool()
    async def orders_list(active_only: bool = True, max_orders: Annotated[StrictInt, Field(ge=1, le=100)] = 30,
                          max_pages: Annotated[StrictInt, Field(ge=1, le=20)] = 5) -> CallToolResult:
        """Read this site's orders and shipments. For purchase history use active_only=false; bounds limit coverage."""
        return result(await service.call('orders.list', {'active_only': active_only, 'max_orders': max_orders, 'max_pages': max_pages}))

    @tool()
    async def orders_get(ref: str) -> CallToolResult:
        """Read a returned order ref; retain incomplete shipments/items as partial rather than assuming an empty order."""
        return result(await service.call('orders.get', {'ref': ref}))

    @tool()
    async def orders_schedule(snapshot: dict | None = None, days: Annotated[StrictInt, Field(ge=1, le=31)] = 7,
                              date: str | None = None, warn_days: Annotated[StrictInt, Field(ge=0, le=30)] = 2,
                              max_orders: Annotated[StrictInt, Field(ge=1, le=100)] = 30,
                              max_pages: Annotated[StrictInt, Field(ge=1, le=20)] = 5) -> CallToolResult:
        """Build delivery/pickup dates and pending alerts for this site. Without snapshot refreshes live data; does not acknowledge alerts."""
        return result(await service.call('orders.schedule', present(days=days, date=date, warn_days=warn_days,
                           max_orders=max_orders, max_pages=max_pages), documents={'input': snapshot} if snapshot is not None else None))

    @tool()
    async def orders_enrich(snapshot: dict, max_products: Annotated[StrictInt, Field(ge=1, le=30)] = 10,
                            include_images: bool = False) -> CallToolResult:
        """Attach current product/package measurements to this site's snapshot, preserving unknowns and original observation dates."""
        return result(await service.call('orders.enrich', {'max_products': max_products},
                           documents={'input': snapshot}, artifact=include_images))

    @tool(read_only=False, open_world=False)
    async def orders_ack(fingerprints: list[str]) -> CallToolResult:
        """Acknowledge this site's alert fingerprints only after successful delivery to the user. Uses server-owned state."""
        return result(await service.call('orders.ack', {'fingerprints': fingerprints}))

    if provider == 'ozon':
        @tool()
        async def pickup_code(ref: str) -> CallToolResult:
            """Export the actual Ozon daily numeric pickup card as a private image artifact. Refresh just before forwarding."""
            return result(await service.call('orders.code', {'ref': ref}, artifact=True))

    @tool(open_world=False)
    async def parse_measurements(attributes: list[dict], source_url: str | None = None) -> CallToolResult:
        """Parse labelled weights/dimensions offline, keeping product and package measurements separate."""
        return result(await service.call('measurements.parse', present(attributes=attributes, source_url=source_url)))

    @tool(open_world=False)
    async def session_status() -> CallToolResult:
        """Read saved metadata for this site's login. This is not a live authentication check."""
        return result(await service.call('session.status'))

    @tool()
    async def session_validate() -> CallToolResult:
        """Check this site's actual signed-in state in owned headless Chromium. Preserve network/challenge failures."""
        return result(await service.call('session.validate'))

    @tool(read_only=False, idempotent=False)
    async def session_refresh(profile: str | None = None) -> CallToolResult:
        """Recheck/reuse owned login. An explicit desktop profile imports cookies only when the user authorized that source."""
        return result(await service.call('session.refresh', present(profile=profile)))

    @tool(read_only=False, idempotent=False)
    async def login_start(ttl_seconds: Annotated[StrictInt, Field(ge=60, le=3600)] = 1800) -> CallToolResult:
        """Open/reuse a private local login handoff for this site only. Give its exact handoff_url to the user."""
        return result(await service.call('session.login.start', {'ttl_seconds': ttl_seconds}))

    @tool(open_world=False)
    async def login_status(handoff_id: str) -> CallToolResult:
        """Read this site's login handoff progress without credentials or screenshots."""
        return result(await service.call('session.login.status', {'handoff_id': handoff_id}))

    @tool(read_only=False, idempotent=False)
    async def login_finish(handoff_id: str) -> CallToolResult:
        """Verify this site's actual account after the user completes login, closing only its handoff on success."""
        return result(await service.call('session.login.finish', {'handoff_id': handoff_id}))

    @tool(read_only=False)
    async def login_cancel(handoff_id: str) -> CallToolResult:
        """Close this site's login handoff, retaining saved access."""
        return result(await service.call('session.login.cancel', {'handoff_id': handoff_id}))

    @tool(read_only=False, destructive=True, open_world=False)
    async def session_forget() -> CallToolResult:
        """Delete only this site's local saved access when explicitly requested. Does not revoke the server-side session."""
        return result(await service.call('session.forget'))

    return server


def main(provider):
    os.umask(0o077)
    create_server(provider).run(transport='stdio')
