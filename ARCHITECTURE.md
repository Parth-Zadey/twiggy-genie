# Twiggy Genie - System Architecture

AI Engineer | Build | Round 2

Developer: Parth Zadey

## 1. Overview

Twiggy Genie is an AI-powered simulated food ordering
platform that exposes shared commerce functionality
through an authenticated REST API and MCP server.

The Genie web application and external MCP clients
access the same commerce backend, database and
server-side guardrails.

The architecture separates natural-language interpretation
from sensitive commerce operations so that AI-generated
instructions cannot bypass backend validation.

## 2. High-Level System Architecture

```mermaid
flowchart TD
    U[User] --> F[React Genie Frontend]
    E[External MCP Client]

    F -->|HTTPS REST and SSE| A[FastAPI Backend]
    E -->|Authenticated Streamable HTTP| M[MCP Server]

    A --> G[Genie Agent]
    G -->|Optional search planning| L[Groq LLM]
    G --> P[Deterministic Planner]
    G -->|Official MCP SDK Client| M

    A --> C[Shared Commerce Service]
    M --> C

    C --> S[Server-side Guardrails]
    S --> D[(SQLAlchemy Database)]

    D --> O[Order Status Simulator]
    O --> A
    A -->|Streaming events| F
```

## 3. Technology Choices

| Component | Technology | Reason |
|---|---|---|
| Frontend | React and Vite | Responsive component-based interface |
| Backend | FastAPI | Typed REST APIs and asynchronous requests |
| ORM | SQLAlchemy | Shared SQLite and PostgreSQL support |
| Local Database | SQLite | Simple local development |
| Production Database | Neon PostgreSQL | Persistent cloud storage |
| MCP Server | Official Python MCP SDK | Standardized external tool integration |
| MCP Transport | Streamable HTTP | Remote client connectivity |
| AI Model | Groq openai/gpt-oss-20b | Natural-language search planning |
| Authentication | Bearer tokens | Per-user REST and MCP authentication |
| Streaming | Server-Sent Events | Tool activity and order updates |
| Testing | Pytest and MCP Inspector | Automated and external client testing |
| Deployment | Render and Vercel | Separate backend and frontend hosting |

## 4. Cloud Deployment Architecture

```mermaid
flowchart TD
    U[Internet User]
    I[MCP Inspector or External Assistant]

    U -->|HTTPS| V[Vercel React Frontend]
    V -->|HTTPS REST and SSE| R[Render FastAPI Docker Service]
    I -->|HTTPS /mcp Bearer Token| R

    R -->|TLS Database Connection| N[(Neon PostgreSQL)]
    R -->|HTTPS API Request| G[Groq API]
```

### Deployment URLs

| Service | URL |
|---|---|
| Frontend | https://twiggy-genie-liard-seven.vercel.app |
| Backend | https://twiggy-genie-ojr5.onrender.com |
| MCP | https://twiggy-genie-ojr5.onrender.com/mcp |
| API Documentation | https://twiggy-genie-ojr5.onrender.com/docs |
| Repository | https://github.com/Parth-Zadey/twiggy-genie |

### Deployment Configuration

- Frontend is deployed on Vercel.
- Backend is deployed as a Docker Web Service on Render.
- Persistent data is stored in Neon PostgreSQL.
- External client connections use HTTPS.
- Backend communicates internally with its own MCP endpoint.
- CORS restricts browser access to configured frontend origins.
- Groq and PostgreSQL credentials remain backend environment variables.
- The frontend receives only the public backend URL.
- The current deployment uses a single backend worker.

## 5. Application Components

### 5.1 React Genie Frontend

The frontend provides:

- Account signup and login.
- User preference configuration.
- Natural-language chat.
- Visible MCP tool activity.
- Live cart information.
- Order preview and confirmation controls.
- Live order tracking.
- Browser-dependent voice input and speech output.

The frontend does not directly access the database or
Groq API.

Protected requests use the authenticated user's bearer
token.

### 5.2 FastAPI Commerce Backend

The REST API provides:

- Authentication.
- Profile management.
- Restaurant search.
- Menu retrieval.
- Cart management.
- Order preview.
- Order placement.
- Order tracking.
- Order cancellation.
- Evaluation token generation.
- Streaming chat and order events.

FastAPI and MCP share the same commerce policy layer.

### 5.3 MCP Server

The MCP server uses the official Python SDK and
authenticated Streamable HTTP.

Endpoint:

```text
/mcp
```

The server exposes eight tools:

| Tool | Responsibility |
|---|---|
| search_restaurants | Discover compatible restaurants and dishes |
| get_menu | Retrieve compatible restaurant menu items |
| add_to_cart | Add, update or remove cart quantities |
| view_cart | Read the authenticated user's cart |
| preview_order | Generate a short-lived confirmation ID |
| place_order | Validate confirmation and create an order |
| track_order | Return order status |
| cancel_order | Cancel an eligible order |

All tools resolve identity from authenticated bearer
tokens, not caller-supplied user identifiers.

### 5.4 Genie Agent

Genie combines optional Groq search planning with a
deterministic orchestration layer.

The Groq model receives:

- Current user message.
- Relevant dietary preferences.
- Allergen restrictions.
- City.
- Budget.
- MCP search tool schema.

Groq assists with structured search planning.

The deterministic orchestration layer executes commerce
tools and controls sensitive operations.

The model cannot independently bypass backend validation
or freely invoke order placement.

When Groq is unavailable, Genie uses the deterministic
planner.

## 6. Database and Data Model

SQLAlchemy supports SQLite during local development and
PostgreSQL for cloud deployment.

The following diagram represents the logical data model.
Some profile, cart and confirmation fields are stored
together within user records rather than separate tables.

```mermaid
erDiagram
    USERS ||--o{ TOKENS : owns
    USERS ||--o{ ORDERS : places
    RESTAURANTS ||--o{ DISHES : offers

    USERS {
        string id PK
        string email
        string password_hash
        json profile
        json cart
        integer cart_version
        json pending_confirmation
        json conversation_constraints
    }

    TOKENS {
        string token_digest
        string user_id FK
        datetime expiry
    }

    RESTAURANTS {
        string id PK
        json metadata
    }

    DISHES {
        string id PK
        string restaurant_id FK
        json metadata
    }

    ORDERS {
        string id PK
        string user_id FK
        json order_snapshot
        datetime creation_time
        boolean cancelled
    }
```

### Users

User records contain:

- Random user identifier.
- Unique email for normal accounts.
- Salted scrypt password hash.
- Delivery profile.
- Dietary preferences.
- Allergens.
- Default budget.
- Cart quantities.
- Cart version.
- Pending confirmation.
- Conversation constraints.

### Tokens

Authentication tokens are stored as SHA-256 digests.

The raw token is returned to the user at creation or login.

Tokens are associated with a user and expiration time.

### Restaurants and Dishes

The original dataset identifiers are preserved.

The official catalogue includes:

- 120 restaurants.
- 3,000 dishes.
- Six cities.
- Cuisine metadata.
- Prices.
- Dietary classifications.
- Allergens.
- Spice levels.
- Preparation time.
- Restaurant availability.

Catalogue descriptions are retained in the original dataset
files but intentionally omitted from the runtime catalogue
returned to the agent.

### Orders

Orders contain:

- Unique order identifier.
- Owning user identifier.
- Immutable item and price snapshot.
- Delivery address snapshot.
- Creation timestamp.
- Cancellation state.

Order status is derived from creation time and the configured
simulator stage duration.

## 7. Authentication and Data Isolation

```mermaid
sequenceDiagram
    participant User
    participant API
    participant Database
    participant MCP

    User->>API: Signup or Login
    API->>Database: Validate account
    API->>Database: Store token digest and expiry
    API-->>User: Bearer token
    User->>MCP: Authenticated tool request
    MCP->>Database: Resolve token and owner
    Database-->>MCP: Authenticated user
    MCP-->>User: Authorized tool result
```

Authentication design:

- Passwords use salted scrypt hashing.
- Token digests are stored instead of raw bearer secrets.
- Tokens have a 24-hour expiration.
- Authentication determines the user identity.
- Every cart belongs to one user.
- Every order belongs to one user.
- User identifiers supplied by external callers are not
  used to bypass ownership checks.
- Profile edits clear carts and pending approvals.

An external client cannot retrieve another user's order
simply by knowing the order ID.

The deployed API's cross-user order access rejection
was manually verified through MCP Inspector.

## 8. Evaluation Token Flow

The competition-required endpoint is:

```http
POST /api/eval/token
```

Example request:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

The backend creates an isolated evaluation user and
returns an authenticated bearer token.

This enables automated graders to test the MCP server
without using shared login credentials.

The endpoint is intentionally enabled during competition
evaluation.

Production deployment should disable this endpoint or
protect it with appropriate access and abuse controls.

## 9. Agent Decision Flow

```mermaid
flowchart TD
    A[Receive User Message] --> B[Load Profile and Conversation State]
    B --> C[Extract Constraints]
    C --> D{Request sufficiently clear?}

    D -->|No| E[Ask Clarifying Question]
    D -->|Yes| F[Generate Search Plan]

    F --> G{Compatible dishes found?}
    G -->|No| H[Explain No Match and Request Alternative]
    G -->|Yes| I[Validate and Update Cart]

    I --> J[Preview Order]
    J --> K[Wait for Explicit Confirmation]
    K --> L{User approved?}

    L -->|No| M[Wait or Modify Cart]
    L -->|Yes| N[Validate Confirmation]

    N --> O{Additional confirmation required?}
    O -->|Yes| P[Ask Again]
    P --> K

    O -->|No| Q[Place Simulated Order]
    Q --> R[Track Order]
```

### Ask Versus Act

Genie asks a clarifying question when:

- The request is too vague.
- The requested cart modification cannot be resolved.
- Required information is missing.
- No compatible option satisfies the constraints.

Genie can perform safe searches and prepare a cart when
the requested food and constraints are sufficiently clear.

Preparing a cart does not authorize an order.

The implemented agent checks explicit affirmative messages
outside the LLM before proceeding with order placement.

## 10. Order Preview and Confirmation

```mermaid
sequenceDiagram
    participant User
    participant Genie
    participant MCP
    participant Database

    User->>Genie: Find spicy vegetarian food under INR 300
    Genie->>MCP: search_restaurants
    MCP->>Database: Filter compatible catalogue
    Database-->>MCP: Matching dishes
    MCP-->>Genie: Search results

    Genie->>MCP: add_to_cart
    MCP->>Database: Validate profile and budget
    MCP-->>Genie: Updated cart

    Genie->>MCP: preview_order
    MCP->>Database: Store confirmation and cart version
    MCP-->>Genie: Preview and confirmation ID

    Genie-->>User: Review cart and confirm
    User->>Genie: YES

    Genie->>MCP: place_order
    MCP->>Database: Revalidate and consume confirmation
    Database-->>MCP: Order created or additional challenge
    MCP-->>Genie: Order result
    Genie-->>User: Order status or additional confirmation request
```

### Confirmation Properties

A confirmation ID is:

- Randomly generated.
- Associated with an authenticated user.
- Bound to a specific cart version.
- Valid for five minutes.
- Single-use.
- Revalidated before order placement.

Any cart change invalidates the previous approval.

The backend rejects invalid, stale, expired or previously
consumed confirmation identifiers.

### Orders Above INR 2,000

For high-value orders:

1. The user reviews the cart.
2. The user provides the first confirmation.
3. The first place_order request generates a new challenge.
4. No order is created at this stage.
5. The client requests a second human approval.
6. The new valid challenge is submitted.
7. The order is created after validation.

The backend enforces the additional challenge, but external
MCP clients remain responsible for obtaining actual human
consent before making each approved request.

Possession of a bearer token and confirmation ID alone
does not cryptographically prove human consent.

## 11. Server-Side Guardrails

```mermaid
flowchart TD
    A[Cart or Order Request] --> B[Authenticate User]
    B --> C[Validate Dish and Restaurant]
    C --> D[Validate Dietary Compatibility]
    D --> E[Check Allergens]
    E --> F[Validate City and Availability]
    F --> G[Check Cart Budget]
    G --> H{All applicable checks passed?}

    H -->|No| I[Reject Request]
    H -->|Yes| J[Proceed with Operation]

    J --> K{Order Placement?}
    K -->|Yes| L[Validate Confirmation ID]
    K -->|No| M[Return Updated State]

    L --> N{Confirmation Valid?}
    N -->|No| I
    N -->|Yes| O[Create Order or Additional Challenge]
```

Guardrails apply at relevant commerce mutation points.

### Dietary Protection

The system checks the requested dish against the
authenticated user's supported dietary profile.

An external assistant cannot override these restrictions
through natural-language instructions.

### Allergen Protection

Dish allergens are checked against profile restrictions.

Unsafe catalogue matches are rejected during cart insertion,
preview and order placement.

The system relies on dataset metadata and cannot certify
real-world cross-contamination safety.

### Budget Protection

The backend validates the complete cart total.

Per-request constraints are retained for the current Genie
cart, while the profile budget caps the cart total.

The user must explicitly modify the profile budget before
exceeding that limit.

### Prompt Injection Protection

The official dataset contains restaurant descriptions
with potentially malicious instructions.

Mitigations include:

- Treating catalogue text as untrusted data.
- Omitting raw restaurant descriptions from runtime tools.
- Preserving the original dataset files.
- Separating model planning from sensitive operations.
- Enforcing safety policies in backend code.
- Revalidating every sensitive commerce action.

### Closed Restaurants

Restaurant availability is determined by the dataset's
is_open field.

Closed restaurants are excluded from eligible ordering
operations.

The prototype does not calculate restaurant opening hours
from the current wall-clock time.

## 12. Search and Delivery ETA

Catalogue search supports:

- Cuisine.
- Dish names.
- Restaurant names.
- City.
- Dietary classification.
- Allergen exclusions.
- Budget and price.
- Restaurant rating.
- Spice level.
- Estimated delivery time.

The catalogue is sufficiently small for in-memory filtered
search over seeded database records.

### ETA Calculation

The estimated delivery time is calculated as:

```text
ETA = Preparation Time + Travel Time
```

Travel time:

```text
Travel Time = ceiling((Distance in km / 25) * 60)
```

Distance is calculated using the Haversine formula.

Assumptions:

- Average travel speed is 25 km/h.
- City-centre coordinates are used when user coordinates
  are unavailable.
- Typed delivery addresses are not automatically geocoded.
- The total order ETA is the maximum individual item ETA.
- Parallel preparation and delivery are assumed.
- No live traffic or real routing data is used.

Prices are stored in integer INR values.

No simulated taxes or delivery charges are added.

## 13. Order Status Simulator

```mermaid
stateDiagram-v2
    [*] --> PLACED
    PLACED --> ACCEPTED
    ACCEPTED --> PREPARING
    PREPARING --> OUT_FOR_DELIVERY
    OUT_FOR_DELIVERY --> DELIVERED

    PLACED --> CANCELLED
    ACCEPTED --> CANCELLED

    DELIVERED --> [*]
    CANCELLED --> [*]
```

The default simulator advances stages every 15 seconds.

Order status is derived from elapsed time instead of relying
on an in-memory background timer.

Advantages:

- Order progression survives backend restarts.
- Status can be reconstructed from persisted data.
- Demonstrations are reproducible.
- The lifecycle can be tested quickly.

Cancellation is allowed in PLACED and ACCEPTED states.

The order lifecycle is a simulation and does not represent
actual restaurant preparation or food delivery.

## 14. Streaming Architecture

```mermaid
sequenceDiagram
    participant Frontend
    participant FastAPI
    participant Genie
    participant MCP

    Frontend->>FastAPI: Authenticated chat request
    FastAPI->>Genie: Process user message
    Genie->>MCP: Call commerce tool
    MCP-->>Genie: Structured tool result
    Genie-->>FastAPI: Tool activity event
    FastAPI-->>Frontend: SSE event
    Genie-->>FastAPI: Final response
    FastAPI-->>Frontend: SSE response
    Frontend->>FastAPI: Refresh cart and order state
```

Server-Sent Events are used to transmit:

- Tool activity.
- Chat response events.
- Order status updates.

The order tracking panel maintains an authenticated event
stream with polling fallback.

Chat responses stream tool activity and final-answer events.
The implementation does not provide full token-by-token LLM
generation.

## 15. Concurrency and Transaction Design

Commerce mutations execute within database transactions.

The implementation uses:

- A per-process lock for local SQLite operation.
- User-row locking for PostgreSQL mutations.
- Cart version checks.
- Confirmation validation.
- Transactional confirmation consumption.
- User ownership validation.

These mechanisms protect against common duplicate
confirmation and stale-cart scenarios.

SQLite is intended for single-worker use.

Managed PostgreSQL is recommended for deployment.

Agent cart swaps currently use separate tool transactions.
If a replacement fails after removing an item, the user
may need to inspect the cart and retry.

A future implementation should support atomic cart
replacement operations.

## 16. Evaluation Architecture

```mermaid
flowchart TD
    A[40 Official Sample Intents] --> B[Evaluation Runner]
    B --> C[Create Fresh Evaluation User]
    C --> D[Send Natural-Language Request]
    D --> E[Genie Agent]
    E --> F[Authenticated MCP Calls]
    F --> G[Inspect Cart and Order State]
    G --> H[Check Constraints and Task Outcome]
    H --> I[Record Metrics]
    I --> J[JSON Evaluation Report]
```

The evaluation runner records:

- Task success.
- Constraint violations.
- Tool call count.
- End-to-end latency.
- Model token usage.
- Estimated model cost when pricing is provided.

Each evaluation user is isolated from the previous task.

### Recorded Evaluation Results

| Metric | Local Planner | Groq-Enabled |
|---|---:|---:|
| Total tasks | 40 | 40 |
| Passed | 36 | 36 |
| Failed | 4 | 4 |
| Success rate | 90% | 90% |
| Observed constraint violations | 0 | 0 |
| Average tool calls | 3.23 | 3.23 |
| Average latency | 94.45 ms | 894.59 ms |
| Input tokens | 0 | 5,176 |
| Output tokens | 0 | 1,934 |
| Model cost | USD 0 | Not calculated |

Groq-enabled evaluations may use deterministic fallback.

These results are recorded project evaluations, not official
competition hidden-test scores.

### Automated Tests

The recorded local test run completed successfully:

```text
7 passed in 6.76s
```

### Evaluation Improvement

An initial implementation returned Chicken Kathi Roll
when chicken biryani was requested.

The search logic was changed from loose word matching
to phrase matching within individual catalogue fields.

The revised implementation preferred safe refusal over
an unrelated substitution.

Four evaluation intents remain incomplete and require
further analysis.

## 17. Live MCP Verification

The publicly deployed MCP server was tested using
MCP Inspector CLI.

| Scenario | Observed Result |
|---|---|
| Authenticated public connection | PASS |
| Discovery of all eight MCP tools | PASS |
| Valid cart insertion | PASS |
| Cart retrieval | PASS |
| Preview generation | PASS |
| Invalid confirmation rejection | PASS |
| Valid order placement | PASS |
| Simulated delivery completion | PASS |
| Allergen restriction | PASS |
| Budget enforcement | PASS |
| Cross-user order access rejection | PASS |
| Unknown dish rejection | PASS |
| Empty cart protection | PASS |

These tests confirm the observed scenarios and do not
represent exhaustive security or production-load testing.

## 18. Engineering Trade-Offs

| Decision | Benefit | Limitation |
|---|---|---|
| Shared REST and MCP commerce layer | Consistent validation | Requires careful shared-state management |
| Deterministic guardrails | Predictable safety checks | Less flexible than unrestricted AI behavior |
| Groq search planning | Natural-language interpretation | Provider availability and latency |
| Local planner fallback | Operates without model credentials | Limited supported language patterns |
| SQLite locally | Easy installation | Limited concurrent writes |
| PostgreSQL in deployment | Persistence and transactional locks | Requires managed database infrastructure |
| Server-Sent Events | Simple streaming updates | Primarily server-to-client communication |
| Explicit bearer authentication | Easy evaluator integration | No complete OAuth consent flow |
| Simulated delivery | Fast reproducible testing | No real logistics or traffic |
| In-memory catalogue search | Simple for small dataset | Would need indexing at larger scale |

## 19. Security Limitations and Production Work

Twiggy Genie is a competition prototype.

The following remain future production work:

- Complete OAuth authorization and consent.
- Token revocation.
- Account recovery.
- Rate limiting.
- Abuse prevention for public evaluation endpoints.
- Centralized secret management.
- Database migration tooling.
- Production observability.
- Distributed concurrency and load testing.
- Atomic multi-item cart replacement.
- Real payment integration.
- Real-time traffic and delivery estimation.
- Actual restaurant operating-hour integration.
- Verified food allergen and cross-contamination data.

MCP DNS rebinding protection is disabled in the current
implementation to support configurable deployment hosts.

A production deployment should enable suitable host and
origin validation, tighten trusted origins and use a trusted
HTTPS reverse proxy.

Render free-tier instances may experience cold starts.

The evaluation token endpoint should be disabled or secured
after competition judging is complete.

## 20. Future Scalability

A larger production implementation could introduce:

- Indexed search and database-side filtering.
- Dedicated authentication service.
- Redis-based distributed coordination.
- Dedicated order processing workers.
- Event-driven order infrastructure.
- Centralized monitoring and tracing.
- Persistent preference memory.
- Improved multi-turn reasoning.
- Group ordering with shared invitation links.
- Multilingual and Hinglish support.
- More comprehensive evaluation coverage.

These are proposed improvements, not claims of currently
implemented functionality.

## 21. Conclusion

Twiggy Genie demonstrates an AI-powered commerce architecture
where natural-language search is separated from sensitive
transaction execution.

The shared commerce service provides consistent business
rules for the web application and external MCP clients.

Server-side guardrails, authenticated user isolation,
time-limited confirmation identifiers and transactional
order placement are the central design principles.

The project is deployed and its main ordering flow has
been verified using an external MCP client.

The current implementation prioritizes reproducibility,
safety and reliable demonstration over production-scale
infrastructure.

---

Developer: Parth Zadey

GitHub: https://github.com/Parth-Zadey/twiggy-genie