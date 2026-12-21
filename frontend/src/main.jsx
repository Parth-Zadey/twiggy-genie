import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];

const allergens = [
  "peanut",
  "tree_nut",
  "dairy",
  "gluten",
  "soy",
  "egg",
  "shellfish",
];

const defaults = {
  city: "Pune",
  diet: "veg",
  allergens: [],
  budget: 500,
  address: "",
};

function App() {
  const [token, setToken] = useState(
    sessionStorage.getItem("twiggy-token") || "",
  );

  const [profile, setProfile] = useState(defaults);
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(false);

  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);

  const [cart, setCart] = useState({
    items: [],
    total: 0,
  });

  const [orders, setOrders] = useState([]);
  const [voice, setVoice] = useState(false);

  const bottom = useRef(null);

  async function api(path, options = {}, t = token) {
    const response = await fetch(BASE + path, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        ...(t
          ? {
              Authorization: "Bearer " + t,
            }
          : {}),
      },
    });

    if (!response.ok) {
      const j = await response.json().catch(() => ({}));

      throw Error(
        typeof j.detail === "string"
          ? j.detail
          : "Request failed. Check the inputs or backend.",
      );
    }

    return response.json();
  }

  async function refresh(t = token) {
    const [c, o] = await Promise.all([
      api("/api/cart", {}, t),
      api("/api/orders", {}, t),
    ]);

    setCart(c);
    setOrders(o);
  }

  useEffect(() => {
    if (!token) return;

    api("/api/profile")
      .then(setProfile)
      .catch(() => {
        setToken("");
        sessionStorage.removeItem("twiggy-token");
      });

    refresh().catch(() => {});

    const id = setInterval(() => {
      refresh().catch(() => {});
    }, 3000);

    return () => clearInterval(id);
  }, [token]);

  useEffect(() => {
    if (!token) return;

    const controller = new AbortController();

    let stop = false;

    async function stream() {
      while (!stop) {
        try {
          const r = await fetch(BASE + "/api/order-events", {
            headers: {
              Authorization: "Bearer " + token,
            },
            signal: controller.signal,
          });

          if (!r.ok) return;

          const reader = r.body.getReader();
          const d = new TextDecoder();

          let b = "";

          while (!stop) {
            const { value, done } = await reader.read();

            if (done) break;

            b += d.decode(value, {
              stream: true,
            });

            const lines = b.split("\n\n");

            b = lines.pop();

            for (const line of lines) {
              if (line.startsWith("data: ")) {
                setOrders(JSON.parse(line.slice(6)));
              }
            }
          }
        } catch (e) {
          if (stop) return;
        }

        await new Promise((resolve) => setTimeout(resolve, 3000));
      }
    }

    stream();

    return () => {
      stop = true;
      controller.abort();
    };
  }, [token]);

  // Fixed useEffect: does not return an unexpected value.
  useEffect(() => {
    bottom.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages]);

  function saveToken(t) {
    sessionStorage.setItem("twiggy-token", t);

    setToken(t);
    setError("");
    setMessages([]);
  }

  async function sign(e) {
    e.preventDefault();
    setError("");

    try {
      const res = await api(
        register ? "/api/signup" : "/api/login",
        {
          method: "POST",
          body: JSON.stringify({
            email,
            password,
            profile,
          }),
        },
        "",
      );

      saveToken(res.token);
    } catch (e) {
      setError(e.message);
    }
  }

  async function demo() {
    try {
      const res = await api(
        "/api/eval/token",
        {
          method: "POST",
          body: JSON.stringify(profile),
        },
        "",
      );

      saveToken(res.token);
    } catch (e) {
      setError(e.message);
    }
  }

  async function saveProfile(e) {
    e.preventDefault();

    try {
      const p = await api("/api/profile", {
        method: "PUT",
        body: JSON.stringify(profile),
      });

      setProfile(p);
      setEditing(false);
      setMessages([]);

      await refresh();
    } catch (e) {
      setError(e.message);
    }
  }

  function change(k, v) {
    setProfile((p) => ({
      ...p,
      [k]: v,
    }));
  }

  const details = (
    <div className="fields">
      <label>
        City
        <select
          value={profile.city}
          onChange={(e) => change("city", e.target.value)}
        >
          {cities.map((c) => (
            <option key={c}>{c}</option>
          ))}
        </select>
      </label>

      <label>
        Diet
        <select
          value={profile.diet}
          onChange={(e) => change("diet", e.target.value)}
        >
          <option value="veg">Vegetarian</option>
          <option value="jain">Jain</option>
          <option value="eggetarian">Eggetarian</option>
          <option value="nonveg">Non-vegetarian</option>
        </select>
      </label>

      <label>
        Default budget ₹
        <input
          type="number"
          min="1"
          max="100000"
          value={profile.budget}
          onChange={(e) => change("budget", +e.target.value)}
          required
        />
      </label>

      <label>
        Delivery address
        <input
          value={profile.address}
          onChange={(e) => change("address", e.target.value)}
          placeholder="Flat, street, area"
        />
      </label>

      <div className="wide">
        <label>Allergens to avoid</label>

        <div className="chips">
          {allergens.map((a) => (
            <button
              type="button"
              key={a}
              className={profile.allergens.includes(a) ? "selected" : ""}
              onClick={() =>
                change(
                  "allergens",
                  profile.allergens.includes(a)
                    ? profile.allergens.filter((x) => x !== a)
                    : [...profile.allergens, a],
                )
              }
            >
              {a.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>
    </div>
  );

  async function send(value = input) {
    const t = value.trim();

    if (!t || busy) return;

    setInput("");
    setBusy(true);
    setError("");

    setMessages((m) => [
      ...m,
      {
        role: "user",
        text: t,
      },
      {
        role: "genie",
        text: "",
        trace: [],
      },
    ]);

    function update(fn) {
      setMessages((m) => [...m.slice(0, -1), fn(m.at(-1))]);
    }

    try {
      const r = await fetch(BASE + "/api/chat", {
        method: "POST",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          text: t,
        }),
      });

      if (!r.ok) {
        throw Error("Chat unavailable");
      }

      const reader = r.body.getReader();
      const decoder = new TextDecoder();

      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();

        if (done) break;

        buffer += decoder.decode(value, {
          stream: true,
        });

        const parts = buffer.split("\n\n");

        buffer = parts.pop();

        for (const part of parts) {
          if (!part.startsWith("data: ")) {
            continue;
          }

          const e = JSON.parse(part.slice(6));

          if (e.type === "tool") {
            update((m) => ({
              ...m,
              trace: [
                ...m.trace,
                {
                  name: e.name,
                  ok: null,
                },
              ],
            }));
          }

          if (e.type === "tool_result") {
            update((m) => ({
              ...m,
              trace: m.trace.map((x, i) =>
                i === m.trace.length - 1
                  ? {
                      ...x,
                      ok: e.ok,
                    }
                  : x,
              ),
            }));
          }

          if (e.type === "answer") {
            update((m) => ({
              ...m,
              text: e.text,
            }));

            if (voice && window.speechSynthesis) {
              speechSynthesis.speak(new SpeechSynthesisUtterance(e.text));
            }
          }
        }
      }

      await refresh();
    } catch (e) {
      update((m) => ({
        ...m,
        text: e.message,
      }));
    } finally {
      setBusy(false);
    }
  }

  function mic() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SR) {
      setError("Speech recognition is not supported in this browser.");
      return;
    }

    const rec = new SR();

    rec.lang = "en-IN";

    rec.onresult = (e) => {
      setInput(e.results[0][0].transcript);
    };

    rec.onerror = () => {
      setError("Microphone not available");
    };

    rec.start();
  }

  return (
    <div className="app">
      <header>
        <a className="brand" href="#">
          <span className="logo">✳</span>
          twiggy
          <span className="brand-accent">genie</span>
        </a>

        <div className="header-right">
          {token ? (
            <>
              <span className="location">⌖ {profile.city}</span>

              <button className="soft" onClick={() => setEditing(true)}>
                Profile
              </button>

              <button
                className="soft"
                onClick={() => {
                  sessionStorage.removeItem("twiggy-token");
                  setToken("");
                  setMessages([]);
                }}
              >
                Sign out
              </button>
            </>
          ) : (
            <span className="location">Your food, on your terms.</span>
          )}
        </div>
      </header>

      {!token ? (
        <main className="login">
          <section className="story">
            <div className="eyebrow">AI-POWERED FOOD ORDERING</div>

            <h1>
              Craving something? <em>Just ask Genie.</em>
            </h1>

            <p>
              Find food that fits your taste, dietary needs, budget and delivery
              time. You’re always in control of the final order.
            </p>

            <div className="food-visual">
              <span>🍛</span>
              <span>🥗</span>
              <span>🍜</span>
            </div>

            <div className="pill">✓ Dietary preferences protected</div>
          </section>

          <section className="auth card">
            <h2>{register ? "Create your account" : "Welcome back"}</h2>

            <p>Your personal food assistant is ready.</p>

            <form onSubmit={sign}>
              <label>
                Email
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                />
              </label>

              <label>
                Password
                <input
                  type="password"
                  minLength="8"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete={register ? "new-password" : "current-password"}
                />
              </label>

              {register && details}

              <button className="primary full">
                {register ? "Create account" : "Sign in"}
              </button>
            </form>

            <button className="link" onClick={() => setRegister(!register)}>
              {register
                ? "Already have an account? Sign in"
                : "New to Twiggy? Create an account"}
            </button>

            <div className="line" />

            <button className="soft full" onClick={demo}>
              Try demo with sample profile
            </button>

            {error && <p className="error">{error}</p>}
          </section>
        </main>
      ) : (
        <main className="workspace">
          <aside className="sidebar">
            <div className="userblock">
              <span className="avatar">✳</span>

              <div>
                <b>Food preferences</b>
                <small>Personalized for you</small>
              </div>
            </div>

            <div className="pref">
              <small>DIET</small>
              <b>{profile.diet}</b>

              <small>BUDGET</small>
              <b>₹{profile.budget}</b>

              <small>AVOIDING</small>
              <b>{profile.allergens.join(", ") || "None selected"}</b>
            </div>

            <button className="soft full" onClick={() => setEditing(true)}>
              Edit preferences
            </button>

            <div className="line" />

            <div className="eyebrow">AI TOOLKIT</div>

            <div className="connection">
              <i /> MCP tools
            </div>

            <small>Orders are simulated. No real payments.</small>

            <div className="line" />

            <label className="voice">
              <input
                type="checkbox"
                checked={voice}
                onChange={(e) => setVoice(e.target.checked)}
              />
              Read replies aloud
            </label>
          </aside>

          <section className="chat card">
            <div className="chat-title">
              <span className="avatar">✳</span>

              <div>
                <h2>Genie</h2>
                <small>AI food assistant</small>
              </div>

              <span className="online">● Online</span>
            </div>

            <div className="conversation">
              {messages.length === 0 && (
                <div className="welcome">
                  <span className="hero-mark">✳</span>

                  <h1>What are you craving?</h1>

                  <p>
                    Tell me what sounds good, your budget, and anything you'd
                    like to avoid.
                  </p>

                  <div className="examples">
                    {[
                      "Something spicy under ₹300 in 30 minutes",
                      "A vegetarian dinner without dairy",
                      "Find a light Jain lunch",
                      "Chicken biryani for two",
                    ].map((t) => (
                      <button
                        className="example"
                        key={t}
                        onClick={() => send(t)}
                      >
                        {t}
                        <span>↗</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((m, i) => (
                <div key={i} className={"message " + m.role}>
                  {m.role === "genie" && (
                    <div className="msg-label">✳ Genie</div>
                  )}

                  {m.trace?.length > 0 && (
                    <details open={busy && i === messages.length - 1}>
                      <summary>Tool activity · {m.trace.length} calls</summary>

                      {m.trace.map((x, k) => (
                        <div className="trace" key={k}>
                          <span>{x.ok === null ? "◌" : x.ok ? "✓" : "×"}</span>

                          {x.name}
                        </div>
                      ))}
                    </details>
                  )}

                  <div className="bubble">{m.text || "Thinking…"}</div>
                </div>
              ))}

              <div ref={bottom} />
            </div>

            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send();
              }}
            >
              <button
                type="button"
                className="mic"
                title="Voice input"
                onClick={mic}
              >
                🎙
              </button>

              <input
                aria-label="Message Genie"
                placeholder="Ask Genie to find food…"
                value={input}
                onChange={(e) => setInput(e.target.value)}
              />

              <button className="primary send" disabled={busy || !input.trim()}>
                ↑
              </button>
            </form>

            <small className="hint">
              Genie will ask before placing any order.
            </small>

            {error && <p className="error">{error}</p>}
          </section>

          <aside className="right">
            <section className="card cart">
              <div className="cart-head">
                <h2>Your cart</h2>

                <span className="count">{cart.items.length}</span>
              </div>

              {cart.items.length === 0 ? (
                <div className="empty">
                  <span>🛍</span>
                  <b>Your cart is empty</b>

                  <small>Ask Genie to find something delicious.</small>
                </div>
              ) : (
                <>
                  {cart.items.map((x) => (
                    <div className="cart-item" key={x.id}>
                      <span className={"diet-dot " + x.veg_type} />

                      <div>
                        <b>{x.name}</b>

                        <small>
                          {x.restaurant} · {x.quantity} × ₹{x.price}
                        </small>
                      </div>

                      <b>₹{x.subtotal}</b>
                    </div>
                  ))}

                  <div className="line" />

                  <div className="total">
                    <span>Total</span>
                    <b>₹{cart.total}</b>
                  </div>

                  <small>
                    Est. {cart.eta_minutes} min · Budget ₹{cart.budget}
                  </small>

                  <button
                    className="primary full"
                    disabled={busy}
                    onClick={() => send("preview")}
                  >
                    Review cart
                  </button>

                  <button
                    className="soft full"
                    disabled={busy}
                    onClick={() => send("yes")}
                  >
                    Confirm reviewed order
                  </button>
                </>
              )}
            </section>

            <section className="card tracking">
              <h2>Order tracking</h2>

              {orders.length ? (
                orders.slice(0, 3).map((o) => (
                  <div key={o.order_id} className="order">
                    <b>{o.order_id}</b>

                    <span className="status">
                      {o.status.replaceAll("_", " ")}
                    </span>

                    <small>
                      ₹{o.total} · {o.items.length} item(s)
                    </small>

                    {["PLACED", "ACCEPTED"].includes(o.status) && (
                      <button
                        className="link"
                        disabled={busy}
                        onClick={() => send("cancel order " + o.order_id)}
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                ))
              ) : (
                <p>No orders yet.</p>
              )}
            </section>
          </aside>
        </main>
      )}

      {editing && (
        <div className="overlay">
          <section className="card modal">
            <h2>Food preferences</h2>

            <p>
              Saving changes clears your cart and previous confirmation for
              safety.
            </p>

            <form onSubmit={saveProfile}>
              {details}

              <button className="primary full">Save preferences</button>

              <button
                className="soft full"
                type="button"
                onClick={() => {
                  setEditing(false);
                  api("/api/profile").then(setProfile);
                }}
              >
                Cancel
              </button>
            </form>

            {error && <p className="error">{error}</p>}
          </section>
        </div>
      )}
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
