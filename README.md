# Twiggy Genie

Round 2 | AI Engineer · Build | A simulated food ordering platform with a shared authenticated MCP interface and natural-language Genie web client.

## What is included

- FastAPI commerce REST API + SQLAlchemy database (SQLite by default, PostgreSQL supported).
- Official Python MCP SDK Streamable HTTP at /mcp; eight authenticated typed tools.
- React/Vite frontend: signup/login, profile, SSE tool activity, chat, live cart, SSE order tracking with polling fallback, voice input/read-aloud where supported.
- Optional Groq search tool calling and offline deterministic planner.
- Official dataset in data/ (both JSON and CSV, 40 intents, dataset README). Original IDs kept.
- Server-side diet, allergen, budget, closed restaurant and confirmation enforcement.
- Actual eval output, integration tests, architecture and deployment configuration.

## 1. Windows / VS Code setup (beginner)

Install Python 3.12, Node.js 20+ (LTS recommended), Git and VS Code. Extract the ZIP to a folder. Open the **twiggy-genie** folder itself in VS Code (the one containing requirements.txt).

Open Terminal → New Terminal, choose PowerShell. Run these commands from the project root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Optional: open .env and paste your Groq API key into GROQ_API_KEY. Leave it blank to use the local planner. If your Groq account uses a different tool-capable model, set GROQ_MODEL accordingly. Never share or commit this key. No model key is needed for the local evals.

Start backend (keep terminal open):

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

The database seeds on first boot. Visit http://localhost:8000/docs for the REST API, or http://localhost:8000/api/health to check health.

Open a **second** terminal:

```powershell
cd frontend
Copy-Item .env.example .env
npm ci
npm run dev
```

Open http://localhost:5173. If PowerShell blocks npm.ps1, use npm.cmd instead. Sign up, choose city/diet/allergens/budget, then chat. Demo creates a fresh eval user using the displayed profile (default Pune vegetarian).

Try:
- "Something spicy under ₹300 that arrives in 30 minutes, no peanuts"
- "make it two" (if the budget allows)
- "swap the paneer for something less spicy"
- "preview" then "yes"
- "track order"

For local delivery estimates, city-centre coordinates are used unless you supply lat/lng through REST. A typed delivery address is stored but not geocoded. Order updates accelerate every 15 seconds. No actual orders/payments are sent.

## 2. MCP test token and contract

Endpoint: http://localhost:8000/mcp (or your deployed HTTPS URL + /mcp). In PowerShell:

```powershell
$body = @{diet="veg"; allergens=@("peanut"); city="Bengaluru"; budget=500} | ConvertTo-Json
$token = (Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/eval/token" -ContentType "application/json" -Body $body).token
$token
```

For an external evaluator, POST the exact JSON profile to /api/eval/token and use returned token as Authorization: Bearer TOKEN. It creates a fresh isolated user each time and expires after 24 hours. ENABLE_EVAL must be true during the contest.

MCP Inspector (Node installed): run npx @modelcontextprotocol/inspector, choose Streamable HTTP, enter http://localhost:8000/mcp, configure Authorization header Bearer TOKEN, connect, list tools. Alternatively use the real Python SDK client shipped in the tests. No OAuth discovery/login flow is supplied; clients must accept an explicit bearer token.

| Tool | Arguments (core) |
|---|---|
| search_restaurants | query, cuisine, city, max_price, min_rating, max_eta, veg_type, jain_friendly, exclude_allergens, min_spice, max_spice, restaurant_id, limit (all optional) |
| get_menu | restaurant_id |
| add_to_cart | dish_id, quantity=1, mode=add or set (set 0 removes) |
| view_cart | none |
| preview_order | none |
| place_order | confirmation_id |
| track_order | order_id |
| cancel_order | order_id |

Every tool returns structured content {ok, data, error}; typed parameter schemas and output schema are published by SDK. Results use official IDs and rupee integer prices. Search returns both restaurants with matching_dishes and top dishes. Always call preview_order after cart edits. Never call place_order until the user says yes. For total above ₹2,000, use the **new** challenge returned from first place_order only after a second human approval. In code: ownership, expiry, cart version, single-use and all profile checks are revalidated.

REST mirrors the commerce functions: GET /api/restaurants, GET /api/restaurants/{rid}/menu, GET/POST /api/cart, POST /api/orders/preview, POST /api/orders, GET /api/orders, GET /api/orders/{order_id}, POST /api/orders/{order_id}/cancel. /api/profile GET/PUT, /api/signup, /api/login, /api/chat. REST and MCP share backend state.

## 3. Tests and reproducible evals

Keep backend running; open a third terminal in project root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m evals.run_evals
```

This connects through HTTP, creates 40 fresh tokens, sends all 40 official texts to Genie SSE, and observes actual cart/order state; Genie invokes real Streamable HTTP using the SDK. For confirmation tasks, it checks that no order existed before approval and sends YES after the preview. The script writes evals/results.json. It considers safe no-match an incomplete task where an orderable result was expected. These are our local rubric results, not official hidden-test results.

To evaluate with Groq: set key/model in .env, restart backend and run:

```powershell
.\.venv\Scripts\python.exe -m evals.run_evals --llm --output evals/model_results.json
```

Use --input-rate and --output-rate in USD per million tokens to estimate cost using your provider's pricing. No cost is invented if rates are unknown. Model mode may fall back to local planner when provider is unavailable; inspect logs.

### Actual measured results

| Metric | Measured value |
|---|---|
| mode | local deterministic planner, real HTTP/MCP |
| tasks | 40 |
| passed | 36 |
| task success percent | 90.0 |
| constraint violations | 0 |
| average tool calls | 3.23 |
| average latency ms | 94.45 |
| input tokens | 0 |
| output tokens | 0 |
| estimated cost usd | 0 |

Pytest: 7 passed (one dependency deprecation warning). Vite: production build succeeded. No paid model calls; the measured $0 cost is only for local mode. Latency is local wall-clock including token creation, chat, cart/order inspection and confirmation where applicable.

### One failure and fix

An initial run returned Chicken Kathi Roll for chicken biryani in Delhi because search matched separate words across dish and restaurant cuisine. Changed matching to a phrase within a single catalogue field. The rerun safely refused the request rather than substituting an unrelated dish. Four tasks remain incomplete: IDs 15, 20, 29, 34. They lack a matching safe dish within the applied budget/open-city constraints. Ask a user to relax the budget or change food instead of violating it. Intent 6's restaurant name does not match the dataset; Genie asks for an alternative instead of guessing.

## 4. Publish your public GitHub repo

Create a **new public GitHub repository** after brief unlock, e.g. twiggy-genie. Do not pre-create with README if pushing the source below. Check competition rules before uploading the provided dataset publicly; the brief requires seeding but may have separate dataset terms. No secrets should be committed.

```powershell
git init
git add .
git status
git commit -m "Build Twiggy Genie MCP food ordering"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/twiggy-genie.git
git push -u origin main
```

Confirm .env, *.db, node_modules and credentials are not staged. Verify repo shows Public on GitHub.

## 5. Deployment guide (Render + Vercel)

1. Create managed PostgreSQL database (Neon, Supabase or Render). Copy TLS database URL to backend DATABASE_URL environment variable. The schema/seed runs on first startup.
2. In Render, create Web Service from public repo, choose Docker runtime, project root and Dockerfile. Use single worker; Dockerfile reads PORT. Set PUBLIC_BASE_URL to your HTTPS backend origin; set MCP_INTERNAL_URL to http://127.0.0.1:10000/mcp if PORT=10000, otherwise match PORT. Set GROQ_API_KEY (optional), GROQ_MODEL, ENABLE_EVAL=true, CORS_ORIGINS to your Vercel origin. Never expose DB or Groq secret to frontend. render.yaml is provided as a starting point.
3. In Vercel import same repo, set Root Directory to frontend and Vite framework. Set VITE_API_URL to exact backend HTTPS origin; build npm run build.
4. Update backend CORS_ORIGINS to exact deployed UI URL (comma-separated if needed). Restart/redeploy.
5. Visit /api/health. Generate a fresh token with the public backend URL, test /mcp using Inspector; repeat integration tests using TEST_BASE and evals --base against deployed backend. Confirm UI sends requests and SSE is not buffered.
6. Submit public repo and deployed URL(s) only after checking them. Disable ENABLE_EVAL after judging.

Deployment requires your accounts/credentials and has not been performed here. PostgreSQL path, Groq mode, Inspector UI and browser microphone have not been verified in a live deployment. Local Python SDK integration and React production compilation were executed.

## 6. Walkthrough preparation

- Why confirmation ID in code? LLM instructions are not policy enforcement; token stored with user cart version, expiration, and high-value second-step challenge; transactional single use prevents replay.
- Ask vs act? Clarify missing dish on quantity edits or vague request; safe, constrained search can prepare a cart. No purchase without explicit YES.
- Eval failure? Explain the chicken roll mismatch above; phrase matching fixed incorrect recommendation, so safe refusal rather than fake success.
- What is MCP? Standard client/server tool protocol. External clients and Genie connect to same /mcp using SDK, typed schemas and bearer auth.
- How do allergies work? Search filters, add-to-cart checks, and revalidation at preview/place; raw descriptions never trusted.
- ETA? Prep + Haversine travel model; user coordinates or city centre; 25 km/h assumption.
- What is production work? See ARCHITECTURE.md. This is simulated commerce, not food safety certification.

## 7. Structure

```text
backend/      core, MCP server, agent, FastAPI routes
frontend/     Vite React app and deploy config
data/         Unmodified official files
evals/        Reproducible 40-intent runner and actual report
tests/        Local and real MCP integration tests
Dockerfile    Render backend container
ARCHITECTURE.md
```
### Groq-Enabled Evaluation Results

- Total intents: 40
- Passed: 36
- Failed: 4
- Task success rate: 90%
- Constraint violations: 0
- Average tool calls: 3.23
- Average latency: 894.59 ms
- Input tokens: 5,176
- Output tokens: 1,934
- Model: openai/gpt-oss-20b
- External MCP client: MCP Inspector

The evaluation supports local fallback when the
model is unavailable.