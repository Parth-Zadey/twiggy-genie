import time
import pytest
from sqlalchemy.orm import Session
from backend.core import (
    init,
    create,
    authenticate,
    Profile,
    dispatch,
    D,
    R,
    Rule,
    engine,
    User,
)


@pytest.fixture(scope="module", autouse=True)
def seed():
    init()


def test_expiry():
    uid = authenticate(create(Profile(city="Pune", budget=1000)))
    d = dispatch(uid, "search_restaurants", {})["dishes"][0]
    dispatch(uid, "add_to_cart", {"dish_id": d["id"]})
    c = dispatch(uid, "preview_order", {})
    with Session(engine) as s, s.begin():
        u = s.get(User, uid)
        u.pending = {**u.pending, "expires": time.time() - 1}
    with pytest.raises(Rule):
        dispatch(uid, "place_order", {"confirmation_id": c["confirmation_id"]})


def test_budget_jain():
    uid = authenticate(
        create(Profile(city="Mumbai", diet="jain", allergens=["gluten"], budget=200))
    )
    d = next(
        d
        for d in D.values()
        if R[d["restaurant_id"]]["city"] == "Mumbai"
        and d["veg_type"] == "veg"
        and not d["jain_friendly"]
    )
    with pytest.raises(Rule):
        dispatch(uid, "add_to_cart", {"dish_id": d["id"]})
    for d in dispatch(uid, "search_restaurants", {})["dishes"]:
        assert d["jain_friendly"] and "gluten" not in d["allergens"]
        with pytest.raises(Rule):
            dispatch(uid, "add_to_cart", {"dish_id": d["id"], "quantity": 100})


def test_simulator():
    from backend.core import Order, status

    o = Order(
        id="TG-demo", user_id="demo", snapshot={}, placed=time.time(), cancelled=0
    )
    assert status(o)["status"] == "PLACED"
    o.placed = time.time() - 20
    assert status(o)["status"] == "ACCEPTED"
    o.placed = time.time() - 35
    assert status(o)["status"] == "PREPARING"
    o.placed = time.time() - 50
    assert status(o)["status"] == "OUT_FOR_DELIVERY"
    o.placed = time.time() - 65
    assert status(o)["status"] == "DELIVERED"
