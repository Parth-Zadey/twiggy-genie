"""
Genie uses the official MCP SDK client for commerce actions.
Explicit order confirmation is enforced by deterministic logic.
"""

import os
import json
import re

from contextlib import asynccontextmanager
from typing import Any

import httpx

from mcp import ClientSession
from mcp.types import TextContent
from mcp.client.streamable_http import streamable_http_client

from .core import profile, chat_state, orders


# --------------------------------------------------
# MCP CLIENT CONNECTION
# --------------------------------------------------

@asynccontextmanager
async def client(token):
    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + token},
        timeout=30,
        trust_env=False
    ) as http:

        async with streamable_http_client(
            os.getenv(
                "MCP_INTERNAL_URL",
                "http://127.0.0.1:8000/mcp"
            ),
            http_client=http
        ) as (r, w, _):

            async with ClientSession(r, w) as session:
                await session.initialize()
                yield session


# --------------------------------------------------
# NATURAL LANGUAGE PARSER
# --------------------------------------------------

def parse(text: str) -> tuple[dict[str, Any], int]:

    t = text.lower().replace("₹", "").replace(",", "")

    filters: dict[str, Any] = {}

    # Budget

    m = re.search(
        r"(?:under|below|within|budget(?: of)?|up to|max|less than)\s*(\d+)",
        t
    )

    if m:
        filters["max_price"] = int(m[1])

    # Delivery time

    m = re.search(r"(\d+)\s*(?:minutes|mins|min)\b", t)

    if m:
        filters["max_eta"] = int(m[1])

    # Spice preference

    if re.search(r"\b(spicy|teekha|tikha)\b", t):
        filters["min_spice"] = 3

    if "less spicy" in t or "mild" in t:
        filters.pop("min_spice", None)
        filters["max_spice"] = 2

    # Dietary preference

    if re.search(r"\b(jain)\b", t):
        filters["jain_friendly"] = True

    if "vegetarian" in t or re.search(r"\bveg\b", t):
        filters["veg_type"] = "veg"

    # Allergen restrictions

    excluded = []

    allergen_patterns = {
        "peanut": "peanuts?",
        "tree_nut": "(?:tree nuts?|nuts?)",
        "dairy": "(?:dairy|milk)",
        "gluten": "gluten",
        "soy": "soy",
        "egg": "eggs?",
        "shellfish": "shellfish"
    }

    for allergen, pattern in allergen_patterns.items():

        if (
            re.search(
                r"(?:no|without|allergic to|avoid)\s+" + pattern,
                t
            )
            or re.search(pattern + r"[ -]free", t)
        ):
            excluded.append(allergen)

    filters["exclude_allergens"] = excluded

    # Cuisine preference

    cuisines = [
        "south indian",
        "north indian",
        "chinese",
        "street food",
        "healthy",
        "seafood",
        "dessert"
    ]

    for cuisine in cuisines:

        if cuisine in t:

            filters["cuisine"] = (
                "Desserts"
                if cuisine == "dessert"
                else cuisine.title()
            )

            break

    # Dish preference

    dishes = [
        "paneer biryani",
        "chicken biryani",
        "prawn curry",
        "egg fried rice",
        "masala dosa",
        "paneer",
        "pizza",
        "burger",
        "biryani",
        "idli",
        "vada pav",
        "gulab jamun",
        "dal",
        "noodles",
        "rice",
        "chicken",
        "fish",
        "pasta"
    ]

    for dish in dishes:

        if dish in t:
            filters["query"] = dish
            break

    # Quantity extraction

    m = re.search(
        r"\b(\d+)\s+(?:paneer|chicken|biryani|dosa|idli|orders?|servings?|meals?|people|pizzas?)",
        t
    )

    if m:
        qty = int(m[1])

    elif (
        "for two" in t
        or "make it two" in t
        or "for 2" in t
    ):
        qty = 2

    else:
        qty = 1

    if qty > 1 and "max_price" in filters:
        filters["max_price"] //= qty

    return filters, qty


# --------------------------------------------------
# CART RESPONSE FORMATTER
# --------------------------------------------------

def result_text(cart: dict[str, Any]) -> str:

    items = ", ".join(
        f'{x["quantity"]} × {x["name"]}'
        for x in cart["items"]
    )

    return (
        items
        + f' — ₹{cart["total"]}, '
        + f'estimated {cart["eta_minutes"]} min.'
    )


# --------------------------------------------------
# GENIE AGENT
# --------------------------------------------------

async def respond(
    uid,
    token,
    text,
    emit,
    use_llm=True
):

    state = chat_state(uid)
    p = profile(uid)

    t = text.strip().lower()

    calls = 0

    usage = {
        "input_tokens": 0,
        "output_tokens": 0
    }

    async with client(token) as session:

        # ------------------------------------------
        # EXECUTE MCP TOOLS
        # ------------------------------------------

        async def tool(
            name: str,
            args: dict[str, Any] | None = None
        ) -> dict[str, Any]:

            nonlocal calls

            args = args or {}
            calls += 1

            await emit({
                "type": "tool",
                "name": name,
                "args": {
                    k: v
                    for k, v in args.items()
                    if k != "confirmation_id"
                }
            })

            r = await session.call_tool(name, args)

            out: dict[str, Any] = (
                r.structuredContent or {}
            )

            # Safely handle MCP text content.

            if not out and r.content:

                try:
                    content = r.content[0]

                    if isinstance(content, TextContent):

                        decoded = json.loads(content.text)

                        if isinstance(decoded, dict):
                            out = decoded

                except (ValueError, TypeError):
                    pass

            await emit({
                "type": "tool_result",
                "name": name,
                "ok": out.get("ok", False)
            })

            if not out.get("ok"):

                return {
                    "error": (
                        out.get("error") or "Tool failed"
                    )
                }

            data = out.get("data")

            if isinstance(data, dict):
                return data

            return {
                "error": "Invalid tool response"
            }

        # ------------------------------------------
        # PREVIEW AND VALIDATE CART
        # ------------------------------------------

        async def preview(prefix=""):

            existing = await tool("view_cart")

            if "error" in existing:
                return existing["error"]

            restrictions = state.get(
                "restrictions",
                {}
            )

            incompatible = any(
                (
                    set(x["allergens"])
                    & set(
                        restrictions.get(
                            "exclude_allergens",
                            []
                        )
                    )
                )
                or (
                    restrictions.get("veg_type") == "veg"
                    and x["veg_type"] != "veg"
                )
                or (
                    restrictions.get("jain_friendly")
                    and not x["jain_friendly"]
                )
                for x in existing.get("items", [])
            )

            if incompatible:
                return (
                    "The cart conflicts with your dietary "
                    "restriction. Remove incompatible items "
                    "before checkout."
                )

            if existing.get("total", 0) > state.get(
                "request_budget",
                p["budget"]
            ):
                return "Your cart exceeds the requested budget."

            c = await tool("preview_order")

            if "error" in c:
                return c["error"]

            state["confirmation_id"] = c["confirmation_id"]

            chat_state(uid, state)

            return (
                prefix
                + result_text(c)
                + "\nDeliver to: "
                + c["address"]
                + ". Reply YES to confirm. "
                + "No order has been placed."
            )

        # ------------------------------------------
        # PROCESS USER MESSAGE
        # ------------------------------------------

        async def process():

            # Explicit order confirmation

            if re.fullmatch(
                r"(yes|confirm|yes please|haan|han|हाँ|place order)[.!]?",
                t
            ):

                cid = state.pop(
                    "confirmation_id",
                    None
                )

                chat_state(uid, state)

                if not cid:
                    return (
                        "Please choose food and review "
                        "a cart preview first."
                    )

                c = await tool(
                    "place_order",
                    {
                        "confirmation_id": cid
                    }
                )

                if "error" in c:
                    return c["error"]

                # Additional confirmation above Rs. 2000

                if c.get("requires_second_confirmation"):

                    state["confirmation_id"] = (
                        c["confirmation_id"]
                    )

                    chat_state(uid, state)

                    return (
                        f'Total ₹{c["total"]} exceeds ₹2,000. '
                        "Reply YES again to approve this amount."
                    )

                chat_state(uid, {})

                return (
                    f'Order placed! {c["order_id"]}. '
                    f'Current status: {c["status"]}.'
                )

            # Invalidate previous approval for new requests

            state.pop("confirmation_id", None)

            chat_state(uid, state)

            if t in (
                "no",
                "no thanks",
                "cancel",
                "nah"
            ):
                return (
                    "Not ordered. "
                    "Your cart is still available."
                )

            # --------------------------------------
            # ORDER TRACKING AND CANCELLATION
            # --------------------------------------

            if (
                "track" in t
                or "status" in t
                or "cancel order" in t
            ):

                match = re.search(
                    r"TG-[a-f0-9]+",
                    text,
                    re.I
                )

                hist = orders(uid)

                oid = (
                    match[0]
                    if match
                    else (
                        hist[0]["order_id"]
                        if hist
                        else None
                    )
                )

                if not oid:
                    return "You have no orders yet."

                c = await tool(
                    "cancel_order"
                    if "cancel" in t
                    else "track_order",
                    {"order_id": oid}
                )

                return c.get(
                    "error",
                    f'{oid}: {c.get("status")}'
                )

            # --------------------------------------
            # VIEW CART
            # --------------------------------------

            current = await tool("view_cart")

            if "error" in current:
                return current["error"]

            if t in (
                "cart",
                "view cart",
                "checkout",
                "preview"
            ):

                if current.get("items"):
                    return await preview()

                return "Your cart is empty."

            # --------------------------------------
            # MULTI-TURN QUANTITY CHANGES
            # --------------------------------------

            if "make it" in t or "remove" in t:

                if not current.get("items"):
                    return (
                        "Which dish would you like to change?"
                    )

                if len(current["items"]) != 1:
                    return "Which cart item should I change?"

                m = re.search(r"\b(\d+)\b", t)

                if "remove" in t:
                    n = 0

                elif m:
                    n = int(m[1])

                else:
                    n = {
                        "one": 1,
                        "two": 2,
                        "three": 3,
                        "four": 4
                    }.get(t.split()[-1])

                if n is None:
                    return "How many servings would you like?"

                prior = state.get(
                    "request_budget",
                    p["budget"]
                )

                if current["items"][0]["price"] * n > prior:

                    return (
                        f"That would exceed your ₹{prior} budget. "
                        "What quantity would you prefer?"
                    )

                c = await tool(
                    "add_to_cart",
                    {
                        "dish_id": current["items"][0]["id"],
                        "quantity": n,
                        "mode": "set"
                    }
                )

                if "error" in c:
                    return c["error"]

                if c["items"]:
                    return await preview()

                return "Removed. Your cart is empty."

            # --------------------------------------
            # PARSE FOOD REQUIREMENTS
            # --------------------------------------

            filters, qty = parse(t)

            previous = state.get(
                "restrictions",
                {}
            )

            exclusions = (
                set(previous.get("exclude_allergens", []))
                | set(filters.get("exclude_allergens", []))
            )

            filters["exclude_allergens"] = sorted(
                exclusions
            )

            if previous.get("jain_friendly"):
                filters["jain_friendly"] = True

            if previous.get("veg_type") == "veg":
                filters["veg_type"] = "veg"

            state["restrictions"] = {
                k: filters[k]
                for k in (
                    "exclude_allergens",
                    "jain_friendly",
                    "veg_type"
                )
                if k in filters
            }

            chat_state(uid, state)

            swapping = (
                "swap" in t or "replace" in t
            )

            # Validate current cart restrictions

            if not swapping and any(
                (
                    set(x["allergens"]) & exclusions
                )
                or (
                    filters.get("veg_type") == "veg"
                    and x["veg_type"] != "veg"
                )
                or (
                    filters.get("jain_friendly")
                    and not x["jain_friendly"]
                )
                for x in current.get("items", [])
            ):

                return (
                    "Your existing cart conflicts with "
                    "the new dietary restriction. "
                    "Please remove the incompatible item first."
                )

            if swapping and not current.get("items"):
                return "Which dish should I swap?"

            if swapping:

                filters.pop("query", None)

                if "less spicy" in t:

                    filters["max_spice"] = max(
                        0,
                        current["items"][0]["spice_level"] - 1
                    )

            # Preference memory from previous orders

            if "usual" in t:

                hist = orders(uid)

                if hist:

                    filters["query"] = (
                        hist[0]["items"][0]["name"]
                    )

                    qty = 1

            # Named restaurant requests

            named = re.search(
                r"(?:order|get food) from ([a-z ]+\d+)",
                t
            )

            if named:
                filters["query"] = named[1].strip()

            # Clarification for vague requests

            if t in (
                "something nice",
                "something good",
                "food",
                "hi",
                "hello",
                "order food",
                "hey"
            ):

                return (
                    "What cuisine or type of food "
                    "would you like?"
                )

            # --------------------------------------
            # GROQ AI TOOL CALLING
            # --------------------------------------

            if use_llm and os.getenv("GROQ_API_KEY"):

                try:

                    schema = (
                        await session.list_tools()
                    ).tools

                    search = next(
                        x for x in schema
                        if x.name == "search_restaurants"
                    )

                    tools = [
                        {
                            "type": "function",
                            "function": {
                                "name": search.name,
                                "description": search.description,
                                "parameters": search.inputSchema
                            }
                        }
                    ]

                    system_prompt = (
                        "You are a food search planner. "
                        "Choose search_restaurants filters "
                        "or ask one clarifying question. "
                        "Never place orders. "
                        "Respect profile. Search only. "
                        "Profile: "
                        + json.dumps({
                            k: p[k]
                            for k in (
                                "diet",
                                "allergens",
                                "city",
                                "budget"
                            )
                        })
                    )

                    async with httpx.AsyncClient(
                        timeout=20,
                        trust_env=False
                    ) as h:

                        response = await h.post(
                            "https://api.groq.com/openai/v1/chat/completions",

                            headers={
                                "Authorization": (
                                    "Bearer "
                                    + os.environ["GROQ_API_KEY"]
                                )
                            },

                            json={
                                "model": os.getenv(
                                    "GROQ_MODEL",
                                    "openai/gpt-oss-20b"
                                ),

                                "messages": [
                                    {
                                        "role": "system",
                                        "content": system_prompt
                                    },
                                    {
                                        "role": "user",
                                        "content": text
                                    }
                                ],

                                "tools": tools,
                                "tool_choice": "auto",
                                "temperature": 0
                            }
                        )

                        response.raise_for_status()

                        j = response.json()

                        model_usage = j.get(
                            "usage",
                            {}
                        )

                        usage["input_tokens"] += (
                            model_usage.get("prompt_tokens", 0)
                        )

                        usage["output_tokens"] += (
                            model_usage.get("completion_tokens", 0)
                        )

                        msg = j["choices"][0]["message"]

                        tc = msg.get("tool_calls") or []

                        if tc:

                            proposed = json.loads(
                                tc[0]["function"]["arguments"]
                            )

                            allowed = {
                                "query",
                                "cuisine",
                                "veg_type",
                                "jain_friendly",
                                "min_spice",
                                "max_spice",
                                "max_eta",
                                "max_price",
                                "restaurant_id",
                                "min_rating",
                                "exclude_allergens"
                            }

                            proposed = {
                                k: v
                                for k, v in proposed.items()
                                if k in allowed
                                and v is not None
                            }

                            proposed["exclude_allergens"] = list(
                                set(
                                    proposed.get(
                                        "exclude_allergens",
                                        []
                                    )
                                    + filters.get(
                                        "exclude_allergens",
                                        []
                                    )
                                )
                            )

                            # Deterministic user constraints
                            # take priority over model filters.

                            filters = {
                                **proposed,

                                **{
                                    k: v
                                    for k, v in filters.items()
                                    if k != "exclude_allergens"
                                }
                            }

                        elif msg.get("content") and not any(
                            k in filters
                            for k in (
                                "query",
                                "cuisine",
                                "jain_friendly",
                                "max_price",
                                "max_eta",
                                "min_spice",
                                "veg_type"
                            )
                        ):

                            return msg["content"]

                except Exception:

                    await emit({
                        "type": "notice",
                        "text": (
                            "Model unavailable; "
                            "using local search planner."
                        )
                    })

            # --------------------------------------
            # SERVER-SIDE BUDGET GUARDRAILS
            # --------------------------------------

            request_budget = min(

                p["budget"],

                (
                    state.get(
                        "request_budget",
                        p["budget"]
                    )
                    if current.get("items")
                    else p["budget"]
                ),

                (
                    filters.get(
                        "max_price",
                        p["budget"]
                    ) * qty

                    if "max_price" in filters

                    else p["budget"]
                )
            )

            if qty > 100 or qty < 1:

                return (
                    "Choose a quantity between 1 and 100."
                )

            prior_total = (
                0
                if swapping
                else current.get("total", 0)
            )

            cap = (
                request_budget - prior_total
            ) // qty

            if cap <= 0:

                return (
                    "Your requested quantity exceeds "
                    "the budget. Choose fewer servings "
                    "or update your profile budget."
                )

            filters["max_price"] = min(
                filters.get("max_price", cap),
                cap
            )

            if qty >= 10 and p["budget"] < 2000:

                return (
                    "A large order may exceed ₹2,000 "
                    "and your default budget. "
                    "Please update your budget explicitly "
                    "before I prepare it; I will ask twice "
                    "before placing any order above ₹2,000."
                )

            # --------------------------------------
            # SEARCH RESTAURANTS
            # --------------------------------------

            found = await tool(
                "search_restaurants",
                {
                    **filters,
                    "limit": 12
                }
            )

            if "error" in found:
                return found["error"]

            dishes = found.get("dishes", [])

            if swapping:

                current_ids = {
                    x["id"]
                    for x in current["items"]
                }

                dishes = [
                    d for d in dishes
                    if d["id"] not in current_ids
                ]

            if not dishes:

                return (
                    "I couldn't find a matching safe dish "
                    "within your constraints. "
                    "Would you prefer a different dish "
                    "or cuisine?"
                )

            d = dishes[0]

            # --------------------------------------
            # SWAP EXISTING ITEMS
            # --------------------------------------

            if swapping:

                for x in current["items"]:

                    await tool(
                        "add_to_cart",
                        {
                            "dish_id": x["id"],
                            "quantity": 0,
                            "mode": "set"
                        }
                    )

            # --------------------------------------
            # ADD SELECTED DISH TO CART
            # --------------------------------------

            c = await tool(
                "add_to_cart",
                {
                    "dish_id": d["id"],
                    "quantity": qty
                }
            )

            if "error" in c:
                return c["error"]

            state["request_budget"] = request_budget

            return await preview(
                "I found a matching option: "
            )

        # ------------------------------------------
        # GENERATE FINAL RESPONSE
        # ------------------------------------------

        answer = await process()

        await emit({
            "type": "answer",
            "text": answer
        })

        return {
            "text": answer,
            "calls": calls,
            **usage
        }