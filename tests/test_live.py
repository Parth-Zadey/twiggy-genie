"""Live SDK integration. Start backend first (see README)."""

import asyncio, os, time, json
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

BASE = os.getenv("TEST_BASE", "http://127.0.0.1:8000")


def token(diet="veg", allergens=None, budget=500, city="Bengaluru"):
    with httpx.Client(trust_env=False) as h:
        return (
            h.post(
                BASE + "/api/eval/token",
                json={
                    "diet": diet,
                    "allergens": allergens or [],
                    "budget": budget,
                    "city": city,
                },
            )
            .raise_for_status()
            .json()["token"]
        )


async def check():
    t = token(allergens=["peanut"], budget=10000)
    other = token()
    async with httpx.AsyncClient(
        headers={"Authorization": "Bearer " + t}, trust_env=False
    ) as h, streamable_http_client(BASE + "/mcp", http_client=h) as (
        r,
        w,
        _,
    ), ClientSession(
        r, w
    ) as s:
        await s.initialize()
        tools = (await s.list_tools()).tools
        assert {x.name for x in tools} == {
            "search_restaurants",
            "get_menu",
            "add_to_cart",
            "view_cart",
            "preview_order",
            "place_order",
            "track_order",
            "cancel_order",
        }
        assert all(x.inputSchema and x.outputSchema for x in tools)

        async def call(n, a={}):
            return (await s.call_tool(n, a)).structuredContent

        assert not (await call("place_order", {"confirmation_id": "fake"}))["ok"]
        found = (
            await call(
                "search_restaurants", {"max_price": 300, "max_eta": 30, "min_spice": 3}
            )
        )["data"]
        assert found["dishes"] and all(
            d["price"] <= 300
            and d["eta_minutes"] <= 30
            and d["veg_type"] == "veg"
            and "peanut" not in d["allergens"]
            for d in found["dishes"]
        )
        assert all("description" not in x for x in found["restaurants"])
        dish = found["dishes"][0]
        d = dish["id"]
        assert (await call("get_menu", {"restaurant_id": dish["restaurant_id"]}))["ok"]
        import pathlib

        data = json.loads(
            (
                pathlib.Path(__file__).resolve().parents[1] / "data/dishes.json"
            ).read_text()
        )
        rest = json.loads(
            (
                pathlib.Path(__file__).resolve().parents[1] / "data/restaurants.json"
            ).read_text()
        )
        rr = {r["id"]: r for r in rest}
        for condition in [
            lambda d: d["veg_type"] == "nonveg",
            lambda d: "peanut" in d["allergens"],
            lambda d: not rr[d["restaurant_id"]]["is_open"],
        ]:
            x = next(
                (
                    x
                    for x in data
                    if rr[x["restaurant_id"]]["city"] == "Bengaluru" and condition(x)
                ),
                None,
            )
            if x:
                assert not (await call("add_to_cart", {"dish_id": x["id"]}))["ok"]
        assert (await call("add_to_cart", {"dish_id": d}))["ok"]
        cid = (await call("preview_order"))["data"]["confirmation_id"]
        assert (await call("add_to_cart", {"dish_id": d}))["ok"]
        assert not (await call("place_order", {"confirmation_id": cid}))["ok"]
        cid = (await call("preview_order"))["data"]["confirmation_id"]
        async with httpx.AsyncClient(
            headers={"Authorization": "Bearer " + other}, trust_env=False
        ) as h2, streamable_http_client(BASE + "/mcp", http_client=h2) as (
            r2,
            w2,
            _,
        ), ClientSession(
            r2, w2
        ) as s2:
            await s2.initialize()
            assert not (
                await s2.call_tool("place_order", {"confirmation_id": cid})
            ).structuredContent["ok"]
            assert (await s2.call_tool("view_cart", {})).structuredContent["data"][
                "total"
            ] == 0
            order = (await call("place_order", {"confirmation_id": cid}))["data"]
            assert order["status"] == "PLACED"
            assert not (await call("place_order", {"confirmation_id": cid}))["ok"]
            assert not (
                await s2.call_tool("track_order", {"order_id": order["order_id"]})
            ).structuredContent["ok"]
            assert (await call("track_order", {"order_id": order["order_id"]}))["ok"]
            assert (await call("cancel_order", {"order_id": order["order_id"]}))[
                "data"
            ]["status"] == "CANCELLED"
        n = 2000 // dish["price"] + 1
        assert (await call("add_to_cart", {"dish_id": d, "quantity": n}))["ok"]
        cid = (await call("preview_order"))["data"]["confirmation_id"]
        second = (await call("place_order", {"confirmation_id": cid}))["data"]
        assert second["requires_second_confirmation"] and "order_id" not in second
        assert not (await call("place_order", {"confirmation_id": cid}))["ok"]
        assert (
            await call("place_order", {"confirmation_id": second["confirmation_id"]})
        )["data"]["status"] == "PLACED"


def test_mcp_end_to_end():
    asyncio.run(check())


def test_unauthenticated():
    with httpx.Client(trust_env=False) as h:
        assert h.get(BASE + "/api/cart").status_code == 401
        assert (
            h.post(
                BASE + "/mcp",
                headers={"Accept": "application/json, text/event-stream"},
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
            ).status_code
            == 401
        )


def test_signup_login():
    email = f"test-{time.time_ns()}@example.com"
    with httpx.Client(trust_env=False) as h:
        body = {
            "email": email,
            "password": "passw0rd-foo",
            "profile": {"diet": "jain", "city": "Pune", "allergens": ["peanut"]},
        }
        t = h.post(BASE + "/api/signup", json=body).raise_for_status().json()["token"]
        assert (
            h.post(
                BASE + "/api/login", json={"email": email, "password": "badpassw0rd"}
            ).status_code
            == 400
        )
        assert h.post(
            BASE + "/api/login", json={"email": email, "password": body["password"]}
        ).is_success
        assert (
            h.get(
                BASE + "/api/profile", headers={"Authorization": "Bearer " + t}
            ).json()["diet"]
            == "jain"
        )


def test_genie_multiturn_and_profile_isolation():
    t = token(budget=2000)
    with httpx.Client(
        trust_env=False, timeout=30, headers={"Authorization": "Bearer " + t}
    ) as h:

        def ask(text):
            return (
                h.post(BASE + "/api/chat", json={"text": text, "use_llm": False})
                .raise_for_status()
                .text
            )

        assert "Reply YES" in ask("spicy vegetarian food")
        c = h.get(BASE + "/api/cart").json()
        assert c["items"] and not h.get(BASE + "/api/orders").json()
        assert "Reply YES" in ask("make it two")
        c = h.get(BASE + "/api/cart").json()
        assert c["items"][0]["quantity"] == 2
        assert "Order placed" in ask("yes")
        assert len(h.get(BASE + "/api/orders").json()) == 1
        assert "Please choose food" in ask("yes")
