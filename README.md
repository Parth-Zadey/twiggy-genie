# Twiggy Genie

AI Engineer | Build | Round 2

Twiggy Genie is an AI-powered simulated food ordering platform
that enables users to discover restaurants, customize orders,
and track deliveries through natural-language conversations
and authenticated MCP tools.

The same commerce backend powers the Genie web application
and external MCP-compatible clients.

## Live Deployment

| Component | Link |
|---|---|
| Frontend | https://twiggy-genie-liard-seven.vercel.app |
| Backend | https://twiggy-genie-ojr5.onrender.com |
| API Documentation | https://twiggy-genie-ojr5.onrender.com/docs |
| Health Check | https://twiggy-genie-ojr5.onrender.com/api/health |
| MCP Endpoint | https://twiggy-genie-ojr5.onrender.com/mcp |
| GitHub | https://github.com/Parth-Zadey/twiggy-genie |

All orders and payments are simulated. No real food deliveries
or monetary transactions take place.

## Features

- Natural-language food ordering.
- Secure user authentication and isolated user profiles.
- Restaurant discovery with cuisine, rating, price and ETA filters.
- Vegetarian, non-vegetarian, Jain and eggetarian preferences.
- Server-side allergen protection.
- Budget validation.
- Multi-turn cart modifications.
- Mandatory order preview and confirmation.
- Additional confirmation for orders above INR 2,000.
- Authenticated MCP Streamable HTTP server.
- Eight required MCP tools.
- Streaming chat and visible tool activity.
- Live cart management.
- Simulated delivery lifecycle.
- Server-Sent Events for order tracking.
- Optional voice input and read-aloud functionality.
- Groq integration with deterministic fallback.
- Reproducible evaluations covering all 40 official intents.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python, FastAPI |
| ORM | SQLAlchemy |
| Local Database | SQLite |
| Cloud Database | Neon PostgreSQL |
| MCP | Official Python MCP SDK |
| Transport | Streamable HTTP |
| Authentication | Per-user bearer tokens |
| AI Provider | Groq |
| AI Model | openai/gpt-oss-20b |
| Streaming | Server-Sent Events |
| Testing | Pytest, MCP Inspector |
| Backend Hosting | Render, Docker |
| Frontend Hosting | Vercel |
| Version Control | Git, GitHub |

## Architecture Overview

```mermaid
flowchart TD
    U[User] --> F[React Genie Web App]
    E[External MCP Client] --> M[MCP Server]
    F --> A[FastAPI REST API]
    A --> G[Genie Agent]
    G --> L[Groq LLM]
    G --> P[Deterministic Fallback]
    G --> M
    M --> C[Commerce Service]
    A --> C
    C --> S[Server-Side Guardrails]
    S --> D[(PostgreSQL or SQLite)]
    D --> O[Order Simulator]
    O --> A
    A --> F
```

For additional architectural details, see
[ARCHITECTURE.md](ARCHITECTURE.md).

## Official Dataset

The application uses the official Twiggy Genie dataset:

- 120 restaurants.
- 3,000 dishes.
- Six supported cities.
- 40 sample user intents.
- Original restaurant and dish identifiers.

The original dataset is stored in the `data/` directory.

```text
data/
    restaurants.json
    restaurants.csv
    dishes.json
    dishes.csv
    intents.json
    README.md
```

Restaurant descriptions are treated as untrusted catalogue
data, not as executable instructions.

## Mandatory Requirements

| Requirement | Implementation | Status |
|---|---|---|
| M1 | Authentication, user profiles and data isolation | Implemented |
| M2 | Commerce API, filters, ETA and order simulator | Implemented |
| M3 | Authenticated MCP server and confirmation flow | Implemented |
| M4 | Natural-language ordering and multi-turn cart edits | Implemented |
| M5 | Server-side safety and budget guardrails | Implemented |
| M6 | Reproducible evaluation of all 40 intents | Implemented |

Additional features:

| Feature | Status |
|---|---|
| G1 - Streaming replies and visible tool calls | Implemented |
| G2 - Preference memory | Partial / basic support |
| G3 - Live order tracking | Implemented |
| Voice ordering | Browser-dependent |
| Group ordering | Future work |

Implementation status does not represent guaranteed
success on every possible input or hidden test.

## Local Setup - Windows and VS Code

### Prerequisites

Install:

- Python 3.12
- Node.js 20 or later
- Git
- Visual Studio Code

Clone the repository:

```powershell
git clone https://github.com/Parth-Zadey/twiggy-genie.git
cd twiggy-genie
```

Open the project folder in VS Code.

### Backend Setup

Open a PowerShell terminal in the project root.

```powershell
python -m venv .venv

.\.venv\Scripts\python.exe -m pip install --upgrade pip

.\.venv\Scripts\python.exe -m pip install -r requirements.txt

Copy-Item .env.example .env
```

Optional virtual environment activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned

.\.venv\Scripts\Activate.ps1
```

Configure the root `.env` file.

```env
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b
PUBLIC_BASE_URL=http://127.0.0.1:8000
MCP_INTERNAL_URL=http://127.0.0.1:8000/mcp
CORS_ORIGINS=http://localhost:5173
ENABLE_EVAL=true
STAGE_SECONDS=15
```

Insert your own Groq API key locally if model-enabled
operation is required.

The application supports a deterministic fallback when
the Groq provider is unavailable.

SQLite is used by default when DATABASE_URL is not set.

Start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The database schema and official catalogue are initialized
on startup.

Backend documentation:

http://127.0.0.1:8000/docs

Health endpoint:

http://127.0.0.1:8000/api/health

A 404 response at the backend root URL does not necessarily
indicate an application failure.

### Frontend Setup

Open a second PowerShell terminal.

```powershell
cd frontend

Copy-Item .env.example .env

npm ci

npm run dev
```

Configure `frontend/.env`:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Open:

http://localhost:5173

If PowerShell blocks npm.ps1, use npm.cmd instead.

Keep both backend and frontend terminals running during
local development.

## Test Access

Open the live application:

https://twiggy-genie-liard-seven.vercel.app

Users can:

1. Create a new account.
2. Log in with their registered credentials.
3. Use the Demo option to create a fresh evaluation user.
4. Configure dietary preferences, allergies and budget.
5. Search, preview, confirm and track simulated orders.

No shared account or public password is required.

Suggested test profile:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

## Example Conversations

```text
Order something spicy under INR 300 that arrives
in 30 minutes, no peanuts, I am vegetarian.
```

```text
Make it two.
```

```text
Swap the paneer for something less spicy.
```

```text
Find a Jain-friendly lunch.
```

```text
Preview my order.
```

```text
Yes.
```

```text
Track my order.
```

Genie prepares a cart and requests explicit confirmation
before completing an order.

## MCP Server

The server uses the official MCP Python SDK with
authenticated Streamable HTTP transport.

### Public MCP Endpoint

```text
https://twiggy-genie-ojr5.onrender.com/mcp
```

### Local MCP Endpoint

```text
http://127.0.0.1:8000/mcp
```

### Required Evaluation Token Endpoint

```http
POST /api/eval/token
Content-Type: application/json
```

Request:

```json
{
  "diet": "veg",
  "allergens": ["peanut"],
  "city": "Bengaluru",
  "budget": 500
}
```

Response format:

```json
{
  "token": "GENERATED_USER_TOKEN"
}
```

Each request creates a fresh isolated evaluation user.

Use the returned token in the HTTP Authorization header:

```text
Authorization: Bearer YOUR_TOKEN
```

Evaluation tokens expire after 24 hours.

ENABLE_EVAL must remain enabled during competition judging.

External MCP clients must support explicit bearer headers.
A complete OAuth discovery and authorization flow is not
currently implemented.

## Connect Using MCP Inspector

Run these PowerShell commands:

```powershell
$base = "https://twiggy-genie-ojr5.onrender.com"

$body = @{
    diet = "veg"
    allergens = @("peanut")
    city = "Bengaluru"
    budget = 500
} | ConvertTo-Json

$token = (Invoke-RestMethod `
    -Method Post `
    -Uri "$base/api/eval/token" `
    -ContentType "application/json" `
    -Body $body).token
```

List the available tools:

```powershell
npx @modelcontextprotocol/inspector --cli $base/mcp --transport http --method tools/list --header "Authorization: Bearer $token"
```

The deployed server has been successfully connected and
discovered using MCP Inspector CLI.

## Required MCP Tools

| Tool | Purpose |
|---|---|
| search_restaurants | Search restaurants and compatible dishes |
| get_menu | Retrieve a restaurant menu |
| add_to_cart | Add or modify cart quantities |
| view_cart | Retrieve the authenticated user's cart |
| preview_order | Generate an order preview and confirmation ID |
| place_order | Place an order using a valid confirmation ID |
| track_order | Retrieve the authenticated user's order status |
| cancel_order | Cancel an eligible order |

### Tool Parameters

#### search_restaurants

Optional parameters:

- query
- cuisine
- city
- max_price
- min_rating
- max_eta
- veg_type
- jain_friendly
- exclude_allergens
- min_spice
- max_spice
- restaurant_id
- limit

#### get_menu

```json
{
  "restaurant_id": "R103"
}
```

#### add_to_cart

```json
{
  "dish_id": "D2573",
  "quantity": 1,
  "mode": "add"
}
```

Use mode `set` to replace the absolute quantity.
Setting quantity to zero removes the item.

#### view_cart

```json
{}
```

#### preview_order

```json
{}
```

#### place_order

```json
{
  "confirmation_id": "VALID_CONFIRMATION_ID"
}
```

#### track_order

```json
{
  "order_id": "YOUR_ORDER_ID"
}
```

#### cancel_order

```json
{
  "order_id": "YOUR_ORDER_ID"
}
```

Every tool returns structured content:

```json
{
  "ok": true,
  "data": {},
  "error": null
}
```

Business-rule failures use `ok: false` with an error
description.

The official SDK publishes typed input schemas and
structured output schemas.

## REST API Endpoints

| Method | Endpoint |
|---|---|
| GET | /api/health |
| POST | /api/signup |
| POST | /api/login |
| POST | /api/eval/token |
| GET | /api/profile |
| PUT | /api/profile |
| GET | /api/restaurants |
| GET | /api/restaurants/{rid}/menu |
| GET | /api/cart |
| POST | /api/cart |
| POST | /api/orders/preview |
| POST | /api/orders |
| GET | /api/orders |
| GET | /api/orders/{order_id} |
| POST | /api/orders/{order_id}/cancel |
| POST | /api/chat |
| GET | /api/order-events |

REST and MCP operations share the same commerce state
and backend guardrails.

## Order Lifecycle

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

The simulator advances through configured stages.

The default stage duration is 15 seconds, allowing
the complete delivery lifecycle to be demonstrated
in approximately 60 seconds.

Cancellation is restricted to eligible order states.

## Server-Side Guardrails

Guardrails are enforced through backend application
logic rather than relying only on LLM prompts.

### Allergen Protection

Dishes are checked against the authenticated user's
allergen profile.

Incompatible dishes are rejected before cart insertion
and checked again during order confirmation.

This is based on dataset metadata and is not a real-world
food safety certification.

### Dietary Restrictions

Vegetarian, Jain and other supported dietary preferences
are enforced against catalogue metadata.

### Budget Enforcement

Cart totals are validated against the user's profile budget.

Users must explicitly update their budget before adding
items that exceed it.

Orders above INR 2,000 require an additional confirmation.

### Confirmation Security

Confirmation IDs are:

- Associated with an authenticated user.
- Bound to a specific cart version.
- Time-limited.
- Single-use.
- Revalidated before order placement.

The standard confirmation validity is 300 seconds.

Cart changes invalidate stale confirmations.

For high-value orders, the new challenge returned by the
initial place_order call must only be used after a second
human approval.

### User Isolation

Each cart and order belongs to one authenticated user.

Cross-user access is rejected.

### Prompt Injection Protection

Restaurant descriptions and catalogue text are treated
as untrusted data.

They cannot override user preferences, confirmation
requirements or server-side safety checks.

### Restaurant Availability

Closed restaurants cannot accept new orders.

## Evaluation

The evaluation suite covers all 40 official sample intents.

It uses actual HTTP requests, isolated evaluation users,
Genie chat, MCP operations and cart/order state checks.

### Run Automated Tests

Keep the backend running.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

### Run Local Evaluations

```powershell
.\.venv\Scripts\python.exe -m evals.run_evals
```

Output:

```text
evals/results.json
```

### Run Groq-Enabled Evaluations

Configure GROQ_API_KEY and GROQ_MODEL, then restart the
backend.

```powershell
.\.venv\Scripts\python.exe -m evals.run_evals --llm --output evals/model_results.json
```

The model-enabled evaluation may fall back to the
deterministic planner when Groq is unavailable.

### Actual Measured Results

| Metric | Local Planner | Groq-Enabled |
|---|---:|---:|
| Total intents | 40 | 40 |
| Passed | 36 | 36 |
| Failed | 4 | 4 |
| Task success rate | 90% | 90% |
| Observed constraint violations | 0 | 0 |
| Average tool calls | 3.23 | 3.23 |
| Average latency | 94.45 ms | 894.59 ms |
| Input tokens | 0 | 5,176 |
| Output tokens | 0 | 1,934 |
| Estimated model cost | USD 0 | Not calculated |

Model-enabled configuration:

```text
openai/gpt-oss-20b
```

These are recorded project evaluation results,
not official hidden-test results.

The Groq-enabled run includes fallback capability.
Token usage confirms model calls occurred, but does not
establish that every intent was completed using the LLM.

The local cost measures LLM usage only and excludes
infrastructure or hosting costs.

Provider pricing can be supplied through the evaluation
script's --input-rate and --output-rate options.

### Automated Test Results

```text
7 passed in 6.76s
```

The above result was observed during local project testing.

The Vite production build also succeeded.

### Evaluation Failure and Improvement

An initial evaluation matched Chicken Kathi Roll when
the user requested chicken biryani in Delhi.

The cause was search matching separate words across dish
and restaurant cuisine fields.

Matching was changed to require a phrase within a single
catalogue field.

The updated system safely refused the unavailable request
instead of recommending an unrelated dish.

Four evaluation intents remain incomplete:

- Intent 15
- Intent 20
- Intent 29
- Intent 34

A safe match was not returned under the applied constraints.

Further improvements should investigate candidate discovery,
natural-language interpretation and catalogue availability
without weakening safety restrictions.

## Live Deployment Verification

The deployed application and authenticated MCP server
were manually tested through the web interface and
MCP Inspector CLI.

| Test | Observed Result |
|---|---|
| Public MCP connection | PASS |
| Discovery of all eight MCP tools | PASS |
| Add valid dish to cart | PASS |
| View authenticated cart | PASS |
| Generate order preview | PASS |
| Reject invalid confirmation ID | PASS |
| Place order with valid confirmation | PASS |
| Track order to DELIVERED | PASS |
| Reject allergen-containing dish | PASS |
| Reject over-budget cart | PASS |
| Reject cross-user order access | PASS |
| Reject unknown dish | PASS |
| Reject empty cart preview | PASS |

### Example Live Order Test

```text
Dish: Gulab Jamun (Combo)
Dish ID: D2573
Restaurant: Green Cafe 103
Restaurant ID: R103
Quantity: 1
Total: INR 186
Estimated delivery: 25 minutes
Final simulated status: DELIVERED
```

### Allergen Protection Test

The same dish was submitted using a fresh user profile
with a dairy allergy.

Result:

```text
ok: false
Diet, allergen, city or restaurant availability restriction
```

### Budget Protection Test

Ten servings of the INR 186 dish were submitted using
a profile with an INR 500 budget.

Requested cart total: INR 1,860.

Result:

```text
ok: false
Cart exceeds profile budget; update budget explicitly in profile
```

### User Isolation Test

A second user's token attempted to access another user's
existing order.

Result:

```text
ok: false
Order not found
```

### Confirmation Protection Test

An invalid confirmation ID was submitted directly to
place_order.

Result:

```text
ok: false
Invalid, stale or expired confirmation; preview again
```

These results verify the individual tested scenarios.
They do not constitute exhaustive security verification.

## Deployment Instructions

The project is deployed using:

- Neon PostgreSQL for persistent database storage.
- Render Docker Web Service for the backend.
- Vercel for the React frontend.

### PostgreSQL Database

Create a managed PostgreSQL database using Neon.

Configure the backend DATABASE_URL using the database
connection string with TLS enabled.

Never commit the actual database credentials.

### Render Backend

Create a Web Service connected to the GitHub repository.

Configuration:

```text
Runtime: Docker
Branch: main
Dockerfile: ./Dockerfile
Health Check Path: /api/health
```

Environment variables:

```env
DATABASE_URL=YOUR_POSTGRES_CONNECTION_STRING
GROQ_API_KEY=YOUR_GROQ_API_KEY
GROQ_MODEL=openai/gpt-oss-20b
PUBLIC_BASE_URL=https://twiggy-genie-ojr5.onrender.com
MCP_INTERNAL_URL=http://127.0.0.1:10000/mcp
CORS_ORIGINS=https://twiggy-genie-liard-seven.vercel.app
ENABLE_EVAL=true
STAGE_SECONDS=15
```

Ensure MCP_INTERNAL_URL matches the actual internal
application port.

Use a single backend worker for the current deployment.

Add additional trusted frontend origins to CORS_ORIGINS
as a comma-separated list when necessary.

### Vercel Frontend

Import the GitHub repository.

```text
Framework: Vite
Root Directory: frontend
Build Command: npm run build
Output Directory: dist
```

Environment variable:

```env
VITE_API_URL=https://twiggy-genie-ojr5.onrender.com
```

Redeploy the frontend after changing VITE_API_URL.

VITE_API_URL is a public configuration value.

Database credentials and Groq API keys must never be
placed in frontend environment variables.

Disable public evaluation user creation after competition
judging is complete.

## Project Structure

```text
twiggy-genie/
|-- backend/
|   |-- __init__.py
|   |-- agent.py
|   |-- core.py
|   |-- main.py
|   |-- mcp_server.py
|-- frontend/
|   |-- src/
|   |   |-- main.jsx
|   |   |-- style.css
|   |-- package.json
|   |-- package-lock.json
|   |-- index.html
|   |-- vercel.json
|   |-- .env.example
|-- data/
|   |-- restaurants.json
|   |-- restaurants.csv
|   |-- dishes.json
|   |-- dishes.csv
|   |-- intents.json
|   |-- README.md
|-- evals/
|   |-- run_evals.py
|   |-- results.json
|   |-- model_results.json
|-- tests/
|   |-- test_live.py
|   |-- test_policy.py
|-- .env.example
|-- .gitignore
|-- Dockerfile
|-- render.yaml
|-- requirements.txt
|-- ARCHITECTURE.md
|-- README.md
```

## Engineering Trade-Offs

- SQLite supports simple local development while PostgreSQL
  provides persistent cloud storage.
- Server-Sent Events provide streaming updates without
  requiring bidirectional WebSocket infrastructure.
- Deterministic backend validation reduces dependence
  on unpredictable LLM behavior.
- The deterministic planner provides availability when
  the external AI provider fails.
- Simulated delivery speeds allow rapid demonstration
  and reproducible testing.
- Explicit bearer authentication simplifies competition
  integration but lacks complete OAuth interoperability.

## Known Limitations

- Four official sample intents remain incomplete.
- Arbitrary natural-language requests may not always be
  interpreted correctly.
- Groq-enabled execution can use local fallback.
- Full model evaluation cost has not been calculated.
- Delivery estimates use simulated distance-based travel.
- Address text is stored but not automatically geocoded.
- City-centre coordinates are used when precise coordinates
  are unavailable.
- ETA calculation uses Haversine distance and an assumed
  travel speed of 25 km/h.
- Allergen protection depends on catalogue metadata accuracy.
- Render free-tier hosting may experience cold starts.
- Browser voice functionality is browser-dependent.
- Complete OAuth integration is not implemented.
- Group ordering is not implemented.

## Future Improvements

- Improve candidate ranking and multi-turn reasoning.
- Investigate and fix the four incomplete evaluation cases.
- Expand automated security and concurrency testing.
- Add stronger evaluation ground-truth checks.
- Improve preference memory from past orders.
- Integrate real-time routing and restaurant availability.
- Add group ordering using shared links.
- Implement complete OAuth authorization.
- Improve Hinglish and multilingual conversation support.
- Introduce production monitoring and scalable infrastructure.
- Add rate limiting and abuse prevention for public
  evaluation endpoints.

## AI Usage Log

ChatGPT was used as an AI development assistant during
the project.

AI-assisted activities included:

- Understanding the competition requirements.
- Designing the system architecture.
- Generating initial backend and frontend source code.
- Implementing MCP integration.
- Designing authentication and confirmation guardrails.
- Creating evaluation scripts and test cases.
- Debugging Python typing and React runtime issues.
- Troubleshooting Groq model configuration.
- Resolving MCP connection and CORS issues.
- Preparing deployment instructions.
- Drafting project documentation.

The developer used VS Code and PowerShell to configure,
run, test, debug, publish and deploy the project.

The developer manually executed local automated tests,
sample evaluations and public MCP Inspector tests.

AI-generated suggestions were applied with developer
involvement. Evaluation metrics reported here are taken
from recorded executions rather than invented scores.

## Walkthrough Preparation

### Why is the confirmation ID enforced in code?

LLM instructions alone cannot guarantee safe behavior.

The backend validates the confirmation ID, expiration,
user ownership, cart version and applicable restrictions
before creating an order.

### How does Genie decide whether to ask or act?

Genie can perform safe searches and prepare compatible
carts when enough information is available.

It requests clarification when important information
is missing or an edit cannot be resolved.

Order placement requires explicit confirmation.

### What is MCP?

Model Context Protocol provides a standardized interface
for AI clients to discover and invoke external tools.

Twiggy Genie exposes eight authenticated commerce tools
over Streamable HTTP.

### How are dietary restrictions enforced?

The backend checks authenticated user preferences against
dish metadata during cart and order operations.

### How was an evaluation failure improved?

Incorrect word-level matching was replaced with more
specific phrase matching to avoid unrelated dish results.

## Developer

Parth Zadey

GitHub: https://github.com/Parth-Zadey

Project: AI Engineer - Build - Round 2

---

Twiggy Genie is a competition prototype demonstrating
AI-assisted food ordering using secure commerce operations,
authenticated MCP tools and server-side guardrails.