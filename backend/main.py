import asyncio, json, os
from typing import Literal
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from .core import (
    Profile,
    init,
    create,
    authenticate,
    login,
    profile,
    dispatch,
    orders,
    Rule,
)
from .mcp_server import mcp, app as mcp_app
from .agent import respond


@asynccontextmanager
async def lifespan(app):
    init()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="Twiggy Commerce API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)
auth = HTTPBearer(auto_error=False)


def identity(c: HTTPAuthorizationCredentials | None = Depends(auth)):
    uid = authenticate(c.credentials if c else None)
    if not uid:
        raise HTTPException(401, "Invalid bearer token")
    return uid, c.credentials


@app.exception_handler(Rule)
async def rule_handler(request, exc):
    from fastapi.responses import JSONResponse

    return JSONResponse({"detail": str(exc)}, status_code=400)


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)


class Signup(Credentials):
    profile: Profile


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/eval/token")
def eval_token(p: Profile):
    if os.getenv("ENABLE_EVAL", "true").lower() != "true":
        raise HTTPException(403, "Eval disabled")
    return {"token": create(p)}


@app.post("/api/signup")
def signup(body: Signup):
    if "@" not in body.email:
        raise HTTPException(422, "Invalid email")
    return {"token": create(body.profile, body.email.lower().strip(), body.password)}


@app.post("/api/login")
def sign_in(body: Credentials):
    return {"token": login(body.email.lower().strip(), body.password)}


@app.get("/api/profile")
def get_profile(a=Depends(identity)):
    return profile(a[0])


@app.put("/api/profile")
def update_profile(p: Profile, a=Depends(identity)):
    return profile(a[0], p)


@app.get("/api/orders")
def list_orders(a=Depends(identity)):
    return orders(a[0])


@app.get("/api/cart")
def get_cart(a=Depends(identity)):
    return dispatch(a[0], "view_cart", {})


@app.get("/api/restaurants")
def restaurants(
    query: str = "",
    cuisine: str | None = None,
    max_price: int | None = None,
    max_eta: int | None = None,
    min_rating: float | None = None,
    a=Depends(identity),
):
    return dispatch(a[0], "search_restaurants", locals() | {"a": None})


@app.get("/api/restaurants/{rid}/menu")
def menu(rid: str, a=Depends(identity)):
    return dispatch(a[0], "get_menu", {"restaurant_id": rid})


class Chat(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    use_llm: bool = True


@app.post("/api/chat")
async def chat(body: Chat, a=Depends(identity)):
    async def events():
        queue = asyncio.Queue()

        async def emit(event):
            await queue.put(event)

        async def work():
            try:
                result = await respond(*a, body.text, emit, use_llm=body.use_llm)
                await emit({"type": "metrics", **result})
            except Exception as e:
                await emit(
                    {
                        "type": "answer",
                        "text": "Unable to complete request. Please retry.",
                    }
                )
                print("Chat error:", type(e).__name__, str(e))
            finally:
                await queue.put(None)

        task = asyncio.create_task(work())
        try:
            while True:
                e = await queue.get()
                if e is None:
                    break
                yield "data: " + json.dumps(e) + "\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class CartChange(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=0, le=100)
    mode: Literal["add", "set"] = "add"


class Confirmation(BaseModel):
    confirmation_id: str


@app.post("/api/cart")
def change_cart(body: CartChange, a=Depends(identity)):
    return dispatch(a[0], "add_to_cart", body.model_dump())


@app.post("/api/orders/preview")
def preview(a=Depends(identity)):
    return dispatch(a[0], "preview_order", {})


@app.post("/api/orders")
def place(body: Confirmation, a=Depends(identity)):
    return dispatch(a[0], "place_order", body.model_dump())


@app.get("/api/order-events")
async def order_events(request: Request, a=Depends(identity)):
    async def stream():
        previous = None
        while not await request.is_disconnected() and authenticate(a[1]):
            snapshot = json.dumps(orders(a[0]), sort_keys=True)
            if snapshot != previous:
                yield "data: " + snapshot + "\n\n"
                previous = snapshot
            else:
                yield ": heartbeat\n\n"
            await asyncio.sleep(2)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/orders/{order_id}")
def track(order_id: str, a=Depends(identity)):
    return dispatch(a[0], "track_order", {"order_id": order_id})


@app.post("/api/orders/{order_id}/cancel")
def cancel(order_id: str, a=Depends(identity)):
    return dispatch(a[0], "cancel_order", {"order_id": order_id})


app.mount("/", mcp_app)
