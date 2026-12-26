# TwiggyGenie — AI-Powered Food Ordering over MCP

**India AI Open Round 2 — AI Engineer (Build)**

TwiggyGenie is a full-stack, guardrail-enforced AI food ordering platform that lets users order food in natural language through:
1. **Genie Web App** — streaming AI chat with live MCP tool-call traces, dish cards, voice input/output, inline order previews, and live SSE order tracking.
2. **External AI Assistants** — Claude Desktop, Cursor, ChatGPT, or MCP Inspector connected over a remote **Streamable HTTP MCP server** at `/mcp` with per-user Bearer authentication.

---

## Features & Requirement Status

| Requirement | Status | Implementation |
|---|---|---|
| **M1 Auth & Profile** | Implemented & Tested | bcrypt hashing, HMAC-SHA256 hashed bearer tokens, per-user isolation, profile updates, mandatory `POST /api/eval/token` |
| **M2 Commerce API** | Implemented & Tested | 120 restaurants & 3,000 dishes imported with exact IDs (`R001`–`R120`, `D0001`–`D3000`), dynamic ETA (`prep + Haversine travel`), cart, lifecycle simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`), cancellation |
| **M3 Remote MCP Server** | Implemented & Tested | Official Python MCP SDK (`mcp 1.30.0`), Streamable HTTP at `/mcp`, per-user Bearer auth, all **8 exact tools**, mandatory `preview_order → confirmation_id → place_order` |
| **M4 Genie AI Agent** | Implemented & Tested | Gemini (`google-genai`) primary provider, OpenAI-compatible option (Groq/OpenRouter), multi-turn context, clarifying questions, streaming SSE traces, Hinglish support, plus offline deterministic MCP tool router when no API key is configured |
| **M5 Code Guardrails** | Implemented & Tested | Deterministic backend checks: veg/Jain/eggetarian enforcement, conservative allergen blocking (including unknown `null` allergens), closed restaurants rejected, `> ₹2,000` renewed confirmation, prompt-injection detection & sanitization |
| **M6 Evaluation Harness** | Executed (40/40) | `scripts/evaluate.py` runs all 40 official sample intents and saves JSON + Markdown reports |
| **Bonus: Live SSE Tracking** | Implemented | `GET /api/orders/{id}/stream` pushes real-time status updates to `/orders/[id]` |
| **Bonus: Preference Memory** | Implemented | "Your Usual Orders" derived from past non-cancelled orders |
| **Bonus: Voice I/O & Hinglish** | Implemented | Browser Web Speech API microphone + read-aloud button; Hinglish prompts supported |
| **Bonus: Time-of-Day Suggestions** | Implemented | IST breakfast/lunch/snack/dinner personalized suggestions |
| **Frontend Build Check** | Verified (0 errors) | All 12 Next.js 15 + TypeScript + Tailwind pages & components built cleanly (`next build` passed across all 13 routes) |

---

## Project Structure

```text
twiggy-genie/
├── frontend/                     # Next.js 15 + React 19 + TypeScript + Tailwind CSS
│   ├── src/app/                  # 12 pages: /, /login, /signup, /chat, /restaurants,
│   │                             #   /restaurants/[id], /menu, /checkout, /orders,
│   │                             #   /orders/[id], /profile, /settings
│   ├── src/components/           # Modular layout, UI, food cards, cart, chat traces, timeline
│   ├── src/lib/                  # API client, SSE consumer, types, formatters
│   └── src/styles/               # Separate CSS files: tokens.css, animations.css, chat.css
├── backend/
│   ├── app/
│   │   ├── api/                  # FastAPI routers (auth, eval, catalog, cart, orders, chat)
│   │   ├── core/                 # Settings, SQLAlchemy engine, security, constants, rate limit
│   │   ├── models/               # User, AuthToken, Restaurant, Dish, Cart, Order, Confirmation, Chat
│   │   ├── schemas/              # Pydantic request/response + MCP output schemas
│   │   ├── services/             # Guardrails, catalog/ETA, cart, orders, simulator, importer, memory
│   │   ├── agent/                # Gemini provider, OpenAI-compat, MCP tool bridge, orchestrator
│   │   └── main.py               # FastAPI + /mcp mount + auto-seed + simulator lifespan
│   ├── mcp_server/               # Official Python MCP SDK Streamable HTTP server + Bearer auth
│   ├── migrations/               # Alembic migrations (PostgreSQL & SQLite compatible)
│   ├── tests/                    # 22 pytest tests covering REST, guardrails, confirmation & MCP
│   ├── Dockerfile, Procfile, render.yaml
│   └── requirements.txt
├── scripts/
│   ├── import_dataset.py         # Idempotent validated dataset importer
│   ├── evaluate.py               # Reproducible M6 evaluation script (up to 40 intents)
│   └── eval_results/             # Generated JSON & Markdown reports
├── data/                         # Official twiggy_genie_v1 dataset
├── docs/
│   ├── MCP_CLIENT_CONFIG.md      # Claude Desktop / Cursor / MCP Inspector guide
│   └── DEPLOYMENT.md             # Neon/Supabase + Render + Vercel deployment guide
├── ARCHITECTURE.md               # Architecture diagrams, schema, confirmation & guardrail design
├── docker-compose.yml            # PostgreSQL 16 + backend container setup
└── .env.example                  # Placeholder env vars only (no secrets committed)
```

---

## Quick Start (Local Development)

### 1. Backend & MCP Server

```powershell
cd twiggy-genie/backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Configure env (copy from repo root)
copy ..\.env.example .env

# Run migrations & import official dataset (120 restaurants, 3,000 dishes)
alembic upgrade head
python ..\scripts\import_dataset.py

# Start API + MCP server on http://localhost:8000 (MCP at /mcp)
uvicorn app.main:app --reload --port 8000
```

> **Note:** Leave `DATABASE_URL=sqlite:///./twiggy_genie.db` for instant zero-setup local dev, or point `DATABASE_URL` to PostgreSQL (`postgresql+psycopg://...`). Set `GEMINI_API_KEY` in `.env` to enable live Gemini 2.5 Flash function calling.

### 2. Frontend (Next.js)

*(Requires Node.js 18+ LTS installed.)*

```powershell
cd twiggy-genie/frontend
copy .env.local.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

### 3. Optional Docker (PostgreSQL + Backend)

```bash
cp .env.example .env
docker compose up --build
```

---

## Required API & MCP Contract

### Mandatory Evaluation Token Endpoint

```http
POST /api/eval/token
Content-Type: application/json

{
  "diet": "veg",
  "allergens": ["peanuts"],
  "city": "Bengaluru",
  "budget": 500
}
```

Response (`200 OK`):
```json
{
  "token": "tge_..."
}
```

### Key REST Endpoints

| Method & Path | Purpose |
|---|---|
| `POST /api/eval/token` | Create fresh eval user + return Bearer token |
| `POST /api/auth/register` / `login` / `logout` | Account authentication & token revocation |
| `GET /api/auth/me` · `PATCH /api/auth/profile` | Profile, diet, allergens, budget, city/address |
| `GET/POST/DELETE /api/auth/tokens` | Personal MCP token management |
| `GET /api/restaurants` · `GET /api/restaurants/{id}` | Search & filter restaurants with dynamic ETA |
| `GET /api/restaurants/{id}/menu` · `GET /api/dishes/search` | Menu & cross-restaurant dish filters |
| `GET /api/cart` · `POST /api/cart/items` · `PATCH/DELETE /api/cart/items/{dish_id}` | Per-user shopping cart |
| `POST /api/cart/preview` | Validate cart & mint short-lived `confirmation_id` |
| `POST /api/orders` · `GET /api/orders` · `GET /api/orders/{id}` · `POST /api/orders/{id}/cancel` | Order placement, tracking & cancellation |
| `GET /api/orders/{id}/stream` | Live SSE order lifecycle updates |
| `POST /api/chat` | Streaming AI chat (SSE: `meta`, `trace`, `token`, `cards`, `preview`, `cart`, `done`) |
| `GET /api/recommendations/contextual` | Time-of-day prompts + preference memory |

### Exact 8 MCP Tools (Streamable HTTP at `/mcp`)

Every call requires `Authorization: Bearer <token>`.

1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order` *(mints unique, unexpired `confirmation_id` bound to user & cart hash)*
6. `place_order` *(strictly fails without matching `confirmation_id`, or if cart changed, restaurant closed, or > ₹2,000 without renewed confirmation)*
7. `track_order`
8. `cancel_order`

See [docs/MCP_CLIENT_CONFIG.md](docs/MCP_CLIENT_CONFIG.md) for Claude Desktop, Cursor, and MCP Inspector setup.

---

## Automated Tests (Actually Executed)

```powershell
.\twiggy-genie\backend\.venv\Scripts\pytest.exe twiggy-genie\backend\tests -v
```

**Latest run:** **22 passed, 0 failed** (1 Starlette deprecation warning from `TestClient`).

Covers: registration/login/profile/logout, mandatory `/api/eval/token`, invalid diet validation, unauthenticated access blocking, restaurant search & dynamic ETA, menu ID preservation, dish filters, prompt-injection detection across all 8 injected dataset restaurants (`R007, R023, R041, R058, R077, R096, R111, R118`), veg/Jain/7-allergen blocking, unknown-allergen conservative blocking, closed-restaurant rejection, `> ₹2,000` renewed confirmation, cross-user isolation, confirmation invalidation on cart mutation, confirmation expiry, duplicate order blocking, restaurant mismatch rejection, lifecycle state progression, order cancellation, MCP Bearer auth, exact 8 MCP tools listing, full MCP end-to-end order flow, SSE streaming chat, and clarifying questions.

---

## Evaluation Results — M6 (Actually Executed)

```powershell
.\twiggy-genie\backend\.venv\Scripts\python.exe twiggy-genie\scripts\evaluate.py --limit 40
```

| Metric | Value |
|---|---|
| **Intents Evaluated** | **40 / 40** (requirement: ≥ 25) |
| **Provider / Mode** | `local_tool_router` / `in_process` *(no `GEMINI_API_KEY` set in local environment)* |
| **Task Success Rate** | **100.0%** (40 / 40 passed) |
| **Constraint Violations** | **0** |
| **Average Tool Calls / Intent** | **3.55** |
| **Average Latency** | **249.9 ms** |
| **Estimated API Cost** | **$0.000000** (local deterministic router; re-run with `GEMINI_API_KEY` to measure live Gemini token cost & latency) |

Reports saved at:
- [scripts/eval_results/latest_report.json](scripts/eval_results/latest_report.json)
- [scripts/eval_results/latest_report.md](scripts/eval_results/latest_report.md)

---

## Deployment

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for step-by-step instructions to deploy PostgreSQL (Neon/Supabase), Backend + `/mcp` (Render/Railway/Docker), and Frontend (Vercel).

---

## AI Usage Log

This implementation was built with AI-assisted engineering (Antigravity) covering architecture scaffolding, SQLAlchemy/Alembic modeling, FastAPI REST APIs, FastMCP Streamable HTTP integration, guardrail enforcement, pytest suite, evaluation harness, Next.js frontend UI, and documentation. All backend tests, dataset import (`120 restaurants, 3,000 dishes`), Alembic migrations, live uvicorn `/mcp` smoke probe, and the 40-intent evaluation script were executed and verified locally in this environment.

## Known Limitations

- **Gemini live API eval**: No `GEMINI_API_KEY` was configured during local verification; the Gemini `google-genai` provider is implemented and ready, and the local deterministic MCP tool router powered the verified offline 40-intent run.
- **Order simulator & rate limiter**: Uses in-process asyncio loop and in-memory sliding-window counters (ideal for single-instance deployment; swap to Redis/Celery for multi-replica production scaling).
- **Deployment status**: Deployment-ready configs (`Dockerfile`, `Procfile`, `render.yaml`, `vercel.json`, `docker-compose.yml`) are complete; live cloud deployment requires your PostgreSQL, Render/Railway, Vercel, and Gemini credentials.
