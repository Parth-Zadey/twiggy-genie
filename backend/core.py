"""Shared transactional commerce policy. No model-generated prices or IDs are trusted."""

import hashlib, json, math, os, re, secrets, time, threading
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import (
    create_engine,
    String,
    Text,
    Integer,
    Float,
    JSON,
    ForeignKey,
    select,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from dotenv import load_dotenv

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
CITIES = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.076, 72.8777),
    "Delhi": (28.6139, 77.209),
    "Hyderabad": (17.385, 78.4867),
    "Pune": (18.5204, 73.8567),
    "Chennai": (13.0827, 80.2707),
}
ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"}


def norm(a):
    a = a.lower().strip().replace(" ", "_").replace("-", "_")
    return {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut",
        "milk": "dairy",
        "eggs": "egg",
        "nuts": "tree_nut",
        "prawns": "shellfish",
    }.get(a, a)


class Profile(BaseModel):
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str
    budget: int = Field(default=500, ge=1, le=100000)
    address: str = Field(default="", max_length=500)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("city")
    @classmethod
    def city_valid(cls, v):
        for c in CITIES:
            if c.lower() == v.lower():
                return c
        raise ValueError("Unsupported city")

    @field_validator("allergens")
    @classmethod
    def allergen_valid(cls, v):
        out = {norm(x) for x in v}
        if "nuts" in [x.lower().strip() for x in v]:
            out.add("peanut")
        if out - ALLERGENS:
            raise ValueError("Unknown allergen; use " + ", ".join(sorted(ALLERGENS)))
        return sorted(out)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    password: Mapped[str | None] = mapped_column(Text)
    profile: Mapped[dict] = mapped_column(JSON)
    cart: Mapped[dict] = mapped_column(JSON, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=0)
    pending: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    chat: Mapped[dict] = mapped_column(JSON, default=dict)


class Token(Base):
    __tablename__ = "tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    expires: Mapped[float] = mapped_column(Float)


class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    placed: Mapped[float] = mapped_column(Float)
    cancelled: Mapped[int] = mapped_column(Integer, default=0)


class Restaurant(Base):
    __tablename__ = "restaurants"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)


class Dish(Base):
    __tablename__ = "dishes"
    id: Mapped[str] = mapped_column(String(20), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    data: Mapped[dict] = mapped_column(JSON)


url = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "twiggy.db"))
if url.startswith("postgres://"):
    url = url.replace("postgres://", "postgresql+psycopg://", 1)
if url.startswith("postgresql://"):
    url = url.replace("postgresql://", "postgresql+psycopg://", 1)
engine = create_engine(
    url,
    connect_args={"check_same_thread": False} if url.startswith("sqlite") else {},
    pool_pre_ping=True,
)
lock = threading.RLock()
R = {}
D = {}


def init():
    Base.metadata.create_all(engine)
    with Session(engine) as s, s.begin():
        if not s.scalar(select(Restaurant.id).limit(1)):
            for row in json.loads((ROOT / "data/restaurants.json").read_text()):
                # Never send untrusted restaurant prose to an agent.
                row = {k: v for k, v in row.items() if k != "description"}
                s.add(Restaurant(id=row["id"], data=row))
            s.flush()
            for row in json.loads((ROOT / "data/dishes.json").read_text()):
                s.add(Dish(id=row["id"], restaurant_id=row["restaurant_id"], data=row))
    with Session(engine) as s:
        R.update({r.id: r.data for r in s.scalars(select(Restaurant))})
        D.update({d.id: d.data for d in s.scalars(select(Dish))})


class Rule(Exception):
    pass


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    )


def issue(s, u):
    t = secrets.token_urlsafe(32)
    s.add(Token(digest=digest(t), user_id=u.id, expires=time.time() + 86400))
    return t


def create(profile, email=None, password=None):
    with lock, Session(engine) as s, s.begin():
        if email and s.scalar(select(User).where(User.email == email)):
            raise Rule("Email already registered")
        u = User(
            id=secrets.token_hex(16),
            email=email,
            password=password_hash(password) if password else None,
            profile=profile.model_dump(),
            cart={},
            chat={},
        )
        s.add(u)
        s.flush()
        return issue(s, u)


def authenticate(token):
    if not token:
        return None
    with Session(engine) as s:
        t = s.get(Token, digest(token))
        return t.user_id if t and t.expires > time.time() else None


def login(email, pw):
    with lock, Session(engine) as s, s.begin():
        u = s.scalar(select(User).where(User.email == email))
        if (
            not u
            or not u.password
            or not secrets.compare_digest(
                u.password, password_hash(pw, u.password.split(":")[0])
            )
        ):
            raise Rule("Invalid credentials")
        return issue(s, u)


def eta(d, p):
    r = R[d["restaurant_id"]]
    lat, lng = CITIES[p["city"]]
    if p.get("lat") is not None and p.get("lng") is not None:
        lat, lng = p["lat"], p["lng"]
    a, b = map(math.radians, [lat, r["lat"]])
    dl = math.radians(r["lng"] - lng)
    h = math.sin((b - a) / 2) ** 2 + math.cos(a) * math.cos(b) * math.sin(dl / 2) ** 2
    km = 6371 * 2 * math.asin(min(1, math.sqrt(h)))
    return d["prep_minutes"] + math.ceil(km / 25 * 60)


def safe(d, p):
    diet = p["diet"]
    t = d["veg_type"]
    return (
        diet == "nonveg"
        or diet == "veg"
        and t == "veg"
        or diet == "jain"
        and t == "veg"
        and d["jain_friendly"]
        or diet == "eggetarian"
        and t in ("veg", "egg")
    ) and not set(map(norm, d["allergens"])) & set(p["allergens"])


def item(d, p):
    return {**d, "restaurant": R[d["restaurant_id"]]["name"], "eta_minutes": eta(d, p)}


def compatible(d, p):
    return (
        safe(d, p)
        and R[d["restaurant_id"]]["city"] == p["city"]
        and R[d["restaurant_id"]]["is_open"]
    )


def cart(u):
    p = u.profile
    items = [
        {**item(D[k], p), "quantity": v, "subtotal": D[k]["price"] * v}
        for k, v in u.cart.items()
    ]
    return {
        "items": items,
        "total": sum(x["subtotal"] for x in items),
        "currency": "INR",
        "eta_minutes": max((x["eta_minutes"] for x in items), default=0),
        "budget": p["budget"],
        "version": u.version,
    }


def invalidate(u):
    u.version += 1
    u.pending = None


def status(o):
    stages = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    stage = (
        "CANCELLED"
        if o.cancelled
        else stages[
            min(
                4,
                int(
                    max(0, time.time() - o.placed)
                    / float(os.getenv("STAGE_SECONDS", "15"))
                ),
            )
        ]
    )
    return {"order_id": o.id, "status": stage, **o.snapshot}


def dispatch(uid, name, args):
    """One per-user DB transaction; row lock for PostgreSQL, process lock for SQLite."""
    with lock, Session(engine) as s, s.begin():
        u = s.scalar(select(User).where(User.id == uid).with_for_update())
        if not u:
            raise Rule("Unauthorized")
        p = u.profile
        if name == "search_restaurants":
            rows = []
            q = (args.get("query") or "").lower().strip()
            for d in D.values():
                r = R[d["restaurant_id"]]
                if not compatible(d, p):
                    continue
                if args.get("city") and args["city"].lower() != r["city"].lower():
                    continue
                if (
                    args.get("cuisine")
                    and args["cuisine"].lower() not in r["cuisine"].lower()
                ):
                    continue
                if q and not any(
                    q in field.lower() for field in (d["name"], r["name"], r["cuisine"])
                ):
                    continue
                if args.get("restaurant_id") and r["id"] != args["restaurant_id"]:
                    continue
                if args.get("veg_type") and d["veg_type"] != args["veg_type"]:
                    continue
                if args.get("jain_friendly") and not d["jain_friendly"]:
                    continue
                if set(map(norm, args.get("exclude_allergens") or [])) & set(
                    d["allergens"]
                ):
                    continue
                if d["price"] > min(p["budget"], args.get("max_price") or p["budget"]):
                    continue
                if (
                    args.get("min_rating") is not None
                    and r["rating"] < args["min_rating"]
                ):
                    continue
                if args.get("max_eta") is not None and eta(d, p) > args["max_eta"]:
                    continue
                if (
                    args.get("min_spice") is not None
                    and d["spice_level"] < args["min_spice"]
                ):
                    continue
                if (
                    args.get("max_spice") is not None
                    and d["spice_level"] > args["max_spice"]
                ):
                    continue
                rows.append(item(d, p))
            rows.sort(
                key=lambda x: (-x["rating"], x["price"], x["eta_minutes"], x["id"])
            )
            groups = {}
            for d in rows:
                rid = d["restaurant_id"]
                groups.setdefault(rid, {**R[rid], "matching_dishes": []})[
                    "matching_dishes"
                ].append(d)
            limit = min(50, max(1, args.get("limit", 12)))
            return {
                "restaurants": (
                    list(groups.values())[:limit]
                    if args.get("include_all")
                    else [
                        {**r, "matching_dishes": r["matching_dishes"][:5]}
                        for r in list(groups.values())[:limit]
                    ]
                ),
                "dishes": rows[:limit],
                "match_count": len(rows),
            }
        if name == "get_menu":
            rid = args["restaurant_id"]
            if rid not in R or R[rid]["city"] != p["city"]:
                raise Rule("Restaurant not found in your city")
            return {
                "restaurant": R[rid],
                "dishes": [
                    item(d, p)
                    for d in D.values()
                    if d["restaurant_id"] == rid and compatible(d, p)
                ],
            }
        if name == "view_cart":
            return cart(u)
        if name == "add_to_cart":
            did = args["dish_id"]
            qty = args.get("quantity", 1)
            mode = args.get("mode", "add")
            if did not in D:
                raise Rule("Unknown dish")
            if not isinstance(qty, int) or qty < 0 or qty > 100:
                raise Rule("Invalid quantity")
            d = D[did]
            c = dict(u.cart)
            new = qty if mode == "set" else c.get(did, 0) + qty
            if new:
                if not compatible(d, p):
                    raise Rule(
                        "Diet, allergen, city or restaurant availability restriction"
                    )
                if new > 100:
                    raise Rule("Quantity exceeds 100")
                c[did] = new
            else:
                c.pop(did, None)
            if sum(D[k]["price"] * v for k, v in c.items()) > p["budget"]:
                raise Rule(
                    "Cart exceeds profile budget; update budget explicitly in profile"
                )
            u.cart = c
            invalidate(u)
            return cart(u)
        if name == "preview_order":
            c = cart(u)
            if not c["items"]:
                raise Rule("Cart is empty")
            if (
                any(not compatible(D[x["id"]], p) for x in c["items"])
                or c["total"] > p["budget"]
            ):
                raise Rule("Cart no longer meets profile constraints")
            cid = secrets.token_urlsafe(32)
            u.pending = {
                "id": cid,
                "version": u.version,
                "expires": time.time() + 300,
                "high_confirmed": False,
            }
            return {
                **c,
                "confirmation_id": cid,
                "expires_in": 300,
                "requires_second_confirmation": c["total"] > 2000,
                "address": p["address"] or p["city"],
            }
        if name == "place_order":
            c = cart(u)
            pending = u.pending
            if (
                not pending
                or not secrets.compare_digest(pending["id"], args["confirmation_id"])
                or pending["expires"] < time.time()
                or pending["version"] != u.version
            ):
                raise Rule("Invalid, stale or expired confirmation; preview again")
            if (
                not c["items"]
                or c["total"] > p["budget"]
                or any(not compatible(D[x["id"]], p) for x in c["items"])
            ):
                raise Rule("Cart no longer valid")
            if c["total"] > 2000 and not pending["high_confirmed"]:
                cid = secrets.token_urlsafe(32)
                u.pending = {
                    **pending,
                    "id": cid,
                    "high_confirmed": True,
                    "expires": time.time() + 300,
                }
                return {
                    "requires_second_confirmation": True,
                    "confirmation_id": cid,
                    "total": c["total"],
                    "message": "Ask the user again before submitting this new confirmation ID.",
                }
            o = Order(
                id="TG-" + secrets.token_hex(8),
                user_id=uid,
                snapshot={**c, "address": p["address"] or p["city"]},
                placed=time.time(),
            )
            s.add(o)
            u.cart = {}
            invalidate(u)
            return status(o)
        if name in ("track_order", "cancel_order"):
            o = s.get(Order, args["order_id"])
            if not o or o.user_id != uid:
                raise Rule("Order not found")
            if name == "cancel_order":
                if status(o)["status"] not in ("PLACED", "ACCEPTED", "CANCELLED"):
                    raise Rule("Too late to cancel")
                o.cancelled = 1
            return status(o)
        raise Rule("Unknown tool")


def profile(uid, new=None):
    with lock, Session(engine) as s, s.begin():
        u = s.scalar(select(User).where(User.id == uid).with_for_update())
        if new:
            u.profile = new.model_dump()
            u.cart = {}
            invalidate(u)
            u.chat = {}
        return u.profile


def orders(uid):
    with Session(engine) as s:
        return [
            status(o)
            for o in s.scalars(
                select(Order).where(Order.user_id == uid).order_by(Order.placed.desc())
            )
        ]


def chat_state(uid, new=None):
    with lock, Session(engine) as s, s.begin():
        u = s.scalar(select(User).where(User.id == uid).with_for_update())
        if new is not None:
            u.chat = new
        return dict(u.chat)
