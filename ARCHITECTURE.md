# Twiggy Genie architecture

## Components

```mermaid
flowchart TD
 A[React Genie web app] -->|Bearer REST and SSE| B[FastAPI]
 X[External MCP client / Inspector] -->|Bearer Streamable HTTP| C[Official MCP SDK /mcp]
 B --> G[Genie orchestrator]
 G -->|SDK ClientSession over HTTP| C
 G -->|Optional search planning tool call| L[Groq]
 C --> P[Shared transactional commerce policy]
 B -->|REST routes| P
 P --> D[(SQLAlchemy SQLite or PostgreSQL)]
 P --> S[Order status derived from elapsed time]
```

## Storage and ownership

- restaurants and dishes: preserved official IDs, JSON metadata, indexed restaurant relationship. Seeded only when empty. The descriptions are intentionally omitted from the runtime catalogue; original files remain unmodified in data/.
- users: random ID, email (unique for normal accounts), salted scrypt password hash, validated profile, cart quantities, cart version, pending confirmation, conversation constraints.
- tokens: SHA-256 token digest, owning user ID, 24-hour expiry; raw tokens only returned at creation/login.
- orders: random ID, owner, immutable item/price/address snapshot, creation time, cancellation flag.
- Every service call resolves the user from the bearer token, never from caller-supplied user ID.
- Commerce mutation runs in one transaction with a per-process lock (SQLite single worker) and user-row lock (PostgreSQL). Production PostgreSQL recommended. Profile edits clear carts and pending approvals.

## Tool flow

```mermaid
sequenceDiagram
 participant User
 participant Genie
 participant MCP
 participant DB
 User->>Genie: Spicy veg under 300
 Genie->>MCP: search_restaurants
 MCP->>DB: Filter by profile, city, open status
 Genie->>MCP: add_to_cart
 MCP->>DB: Validate total, diet, allergen
 Genie->>MCP: preview_order
 MCP->>DB: Store random ID, cart version, expiry
 Genie-->>User: Preview and ask YES
 User->>Genie: YES
 Genie->>MCP: place_order(id)
 MCP->>DB: Revalidate and atomically consume ID
 MCP-->>Genie: Order ID or second confirmation challenge
 Genie-->>User: Status
```

The model only plans search queries. Deterministic orchestration executes search, add, preview and cart edits. The exact affirmative message is checked outside the model; no freeform model output can call place_order. External MCP clients must enforce user consent in their own UI: a bearer token and valid confirmation ID prove possession, not that a human clicked a button. Above ₹2,000 the first place call rotates the challenge and returns without creating an order. The next valid approval creates it. Cart changes invalidate the ID; expiry is five minutes. No payment or actual delivery occurs.

## Search and ETA

Catalogue is small enough for in-memory filtered search across seeded DB rows. Delivery estimate = prep minutes + ceiling(haversine kilometres / 25 km/h × 60). Order estimate is maximum item ETA; this assumes parallel preparation/delivery. City centre is fallback when the profile lacks coordinates. Open status comes from dataset is_open, not local wall-clock operating hours. Search only returns compatible open restaurants in the user's city and matching dishes. get_menu also filters incompatible items. Prices are integers in INR; no simulated taxes or delivery fees.

## Agent and safety

- Groq receives current utterance, a limited profile (diet, allergens, city, budget), and the search tool schema from MCP. It may provide a structured tool call. Local extracted constraints take precedence.
- Local planner runs without a key. It is deliberately limited to supported language patterns; model mode handles broader search planning but has not been live-tested with credentials.
- Raw descriptions are not returned from tools or in model prompts; injection instructions are never executed.
- Profile restrictions hard-enforced at add, preview and place. Request-specific restrictions/budget are retained for the current Genie cart; profile budget always caps total.
- Cancellation allowed at PLACED/ACCEPTED. Simulator derives state by elapsed time, so no background task loses state after restart.

## Limitations and production work

Demo code, not food-allergy certification: catalogue metadata cannot guarantee cross-contamination safety. No real payments, geocoding, delivery logistics, OAuth consent UI, token revocation, account recovery or rate limiting. For a production deployment: implement these, require HTTPS, use managed PostgreSQL, tighten trusted origins/hosts, add abuse protection to eval endpoint, use a secret manager, add observability and migration tooling. The explicit test-token flow is intentionally enabled for competition graders and should be disabled after evaluation. SQLite single-worker only. MCP DNS rebinding protection is disabled for configurable deployed host; deploy behind trusted HTTPS reverse proxy with host validation. Agent cart swap uses separate tool transactions; a failed replacement could leave removed items, so inspect cart and retry. Browser voice input/output varies by browser. Order panel uses an authenticated SSE stream, with polling fallback. SSE streams tool calls and final answer as events, not token-by-token generation.
