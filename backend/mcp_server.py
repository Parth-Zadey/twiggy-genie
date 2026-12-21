"""Official MCP SDK, Streamable HTTP, bearer verifier and typed tool output."""

import os
from typing import Literal, Any
from pydantic import BaseModel
from mcp.server.fastmcp import FastMCP
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.transport_security import TransportSecuritySettings
from .core import authenticate, dispatch, Rule


class Verifier:
    async def verify_token(self, token):
        uid = authenticate(token)
        return (
            AccessToken(token=token, client_id=uid, scopes=["commerce"], subject=uid)
            if uid
            else None
        )


mcp = FastMCP(
    "Twiggy Genie",
    token_verifier=Verifier(),
    auth=AuthSettings(
        issuer_url=os.getenv("PUBLIC_BASE_URL", "http://localhost:8000"),
        resource_server_url=os.getenv("PUBLIC_BASE_URL", "http://localhost:8000")
        + "/mcp",
        required_scopes=["commerce"],
    ),
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


class Result(BaseModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: str | None = None


def run(name, args):
    token = get_access_token()
    if not token:
        return Result(ok=False, error="Unauthorized")
    try:
        return Result(ok=True, data=dispatch(token.client_id, name, args))
    except Rule as e:
        return Result(ok=False, error=str(e))


@mcp.tool()
def search_restaurants(
    query: str = "",
    cuisine: str | None = None,
    city: str | None = None,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta: int | None = None,
    veg_type: Literal["veg", "egg", "nonveg"] | None = None,
    jain_friendly: bool = False,
    exclude_allergens: list[str] | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    restaurant_id: str | None = None,
    limit: int = 12,
) -> Result:
    """Find open restaurants and compatible dishes. Prices and ETA are per serving."""
    return run("search_restaurants", locals())


@mcp.tool()
def get_menu(restaurant_id: str) -> Result:
    """List compatible dishes at a restaurant in the user's city."""
    return run("get_menu", locals())


@mcp.tool()
def add_to_cart(
    dish_id: str, quantity: int = 1, mode: Literal["add", "set"] = "add"
) -> Result:
    """Add servings, or set absolute quantity (zero removes). Server validates profile and total."""
    return run("add_to_cart", locals())


@mcp.tool()
def view_cart() -> Result:
    """View the authenticated user's current cart."""
    return run("view_cart", {})


@mcp.tool()
def preview_order() -> Result:
    """Return total, address and short-lived confirmation ID. Show preview and ask user before placing."""
    return run("preview_order", {})


@mcp.tool()
def place_order(confirmation_id: str) -> Result:
    """Use only after explicit user approval; if a second confirmation is required ask again."""
    return run("place_order", locals())


@mcp.tool()
def track_order(order_id: str) -> Result:
    """Get current simulated status for own order."""
    return run("track_order", locals())


@mcp.tool()
def cancel_order(order_id: str) -> Result:
    """Cancel own order while PLACED or ACCEPTED."""
    return run("cancel_order", locals())


app = mcp.streamable_http_app()
