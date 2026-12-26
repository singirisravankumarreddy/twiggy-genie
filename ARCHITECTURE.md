# TwiggyGenie — System Architecture

## 1. High-Level Architecture

TwiggyGenie consists of **three independent, cleanly integrated components** sharing one source of truth in PostgreSQL (with SQLite fallback for zero-setup local dev & testing):

```mermaid
flowchart LR
    subgraph Clients["Clients"]
        Web["Genie Web App<br/>(Next.js + TS + Tailwind)"]
        Ext["External AI Assistants<br/>(Claude Desktop, Cursor,<br/>ChatGPT, MCP Inspector)"]
        Eval["Eval Harness<br/>(scripts/evaluate.py)"]
    end

    subgraph Backend["FastAPI Backend + MCP Host"]
        API["Twiggy Commerce REST API<br/>(/api/auth, /api/eval/token,<br/>/api/restaurants, /api/cart,<br/>/api/orders, /api/chat)"]
        MCP["Twiggy Remote MCP Server<br/>(Streamable HTTP at /mcp)<br/>Bearer Auth · 8 Typed Tools"]
        Agent["Genie AI Agent<br/>(Gemini / OpenAI-Compat /<br/>Local MCP Tool Router)"]
        Sim["Order Lifecycle Simulator<br/>(asyncio background loop)"]
        Guards["Backend Guardrails Engine<br/>(Diet · Allergens · Closed Rest ·<br/>₹2,000 Re-confirm · Injection Filter)"]
    end

    DB[("PostgreSQL / SQLite<br/>(SQLAlchemy 2 + Alembic)<br/>120 Restaurants · 3,000 Dishes")]

    Web -- "REST + SSE" --> API
    Ext -- "Streamable HTTP + Bearer" --> MCP
    Eval -- "POST /api/eval/token + /api/chat" --> API
    API --> Agent
    Agent -- "Calls exact 8 MCP tools" --> MCP
    API --> Guards
    MCP --> Guards
    Guards --> DB
    Sim --> DB
```

## 2. Component Breakdown

### A. Twiggy Commerce API (`backend/app/`)
- **Auth & Profiles (`auth_service.py`, `api/auth.py`)**: bcrypt password hashing (12 rounds), opaque high-entropy bearer tokens stored strictly as HMAC-SHA256 digests (`auth_tokens` table), revocation on logout, profile updates, and the mandatory `POST /api/eval/token` factory creating isolated eval users.
- **Catalog & Dynamic ETA (`catalog_service.py`, `api/catalog.py`)**: Preserves official dataset IDs (`R001`–`R120`, `D0001`–`D3000`). Computes distance-based ETA dynamically: `prep_minutes + ceil((haversine_km * 1.28 / speed_kmh) * 60) + pickup_buffer`.
- **Cart & Order Service (`cart_service.py`, `order_service.py`)**: Single-restaurant cart enforcement, backend-recalculated subtotal/delivery/GST(5%)/total, atomic order creation, and `OrderConfirmation` lifecycle.
- **Order Lifecycle Simulator (`simulator.py`)**: Advances active orders through `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` and pushes live changes over SSE (`GET /api/orders/{id}/stream`).

### B. Twiggy Remote MCP Server (`backend/mcp_server/`)
- Built with the official Python MCP SDK (`mcp>=1.9.0`, tested on `1.30.0`), using `FastMCP` in `stateless_http=True`, `json_response=True`, Streamable HTTP mode mounted cleanly at `/mcp` (no trailing-slash 307 redirect).
- Every HTTP request passes through `AuthenticatedMCPMiddleware`, which validates `Authorization: Bearer <token>`, binds the token via `ContextVar`, and rejects unauthenticated requests with HTTP `401`.
- Exposes **the exact 8 required tools** with typed Pydantic schemas:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`

### C. Genie Web Application (`frontend/`)
- Next.js App Router + React 19 + TypeScript + Tailwind CSS + semantic HTML5 + separate modular stylesheets (`src/styles/tokens.css`, `animations.css`, `chat.css`).
- Full 12-page experience: Landing, Sign Up, Login, AI Chat (with streaming SSE, tool traces, dish cards, voice input/output, inline confirmation card), Restaurant Discovery, Restaurant Detail, Menu Explorer, Cart Preview & Confirmation, Orders List, Live SSE Order Tracking Detail, Profile, and Settings & MCP Setup.

## 3. Database Schema

```mermaid
erDiagram
    users ||--o{ auth_tokens : has
    users ||--|| carts : owns
    users ||--o{ orders : places
    users ||--o{ conversations : owns
    restaurants ||--o{ dishes : serves
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : referenced_in
    carts ||--o{ order_confirmations : previews
    orders ||--o{ order_items : contains
    orders ||--o{ order_events : logs
    conversations ||--o{ messages : contains
```

Key constraints:
- `users.email` unique index; `auth_tokens.token_hash` unique index.
- `carts.user_id` unique (strictly one active cart per user).
- `cart_items` unique `(cart_id, dish_id)` and `CHECK (quantity >= 1 AND quantity <= 50)`.
- `orders.confirmation_id` unique (database-level guarantee preventing duplicate order placement from a replayed confirmation token).
- `dishes` check constraints for non-negative price/prep time and spice level `0..5`.

## 4. Mandatory Order Confirmation Flow

```mermaid
sequenceDiagram
    actor User
    participant Agent as Genie Agent / External MCP Client
    participant MCP as /mcp (FastMCP)
    participant DB as Order Service & DB

    User->>Agent: "Order the spicy veg dosa"
    Agent->>MCP: add_to_cart(dish_id="D0001", qty=1)
    MCP->>DB: Enforce open restaurant + diet + allergen checks
    DB-->>MCP: Cart updated (version N), stale confirmations invalidated
    Agent->>MCP: preview_order()
    MCP->>DB: Validate all cart items, compute total & SHA-256 cart_hash
    DB-->>MCP: Mint cfm_... (TTL 15 min, bound to user + cart version + hash)
    MCP-->>Agent: Preview summary + confirmation_id + requires_high_value_confirm
    Agent-->>User: Shows cart summary & asks "Confirm?"
    User->>Agent: "Yes, confirm" (plus explicit re-confirm if > ₹2,000)
    Agent->>MCP: place_order(confirmation_id="cfm_...", high_value_confirmed=...)
    MCP->>DB: Verify owner, unconsumed, unexpired, version/hash match, guardrails, >₹2000 flag
    DB-->>MCP: Atomically create Order, consume confirmation, clear cart
    MCP-->>Agent: Order ORD-XXXXXXXX (status: PLACED)
```

## 5. Why Guardrails Live in Code (Not Just Prompts)

| Threat | Prompt-Only Weakness | Code-Level Enforcement (`services/guardrails.py`) |
|---|---|---|
| Allergen leak | LLM can be talked into "just a little" | `check_allergens()` blocks any intersection AND blocks `allergens is None` conservatively on every cart/preview/place call |
| Diet breach | LLM may confuse egg/veg/Jain | `is_diet_compatible()` strictly enforces `veg`, `jain`, `eggetarian`, `nonveg` |
| Closed restaurant | LLM skips checking `is_open` | `enforce_dish_can_be_ordered()` returns HTTP 409 `RESTAURANT_CLOSED` |
| Unconfirmed order | Prompt injection claims "pre-approved" | `place_order` requires a server-minted, unexpired, unconsumed `confirmation_id` matching the cart's exact SHA-256 hash |
| Cart drift after preview | Item added/changed after user said yes | Every cart mutation increments `cart.version` and invalidates all open `OrderConfirmation` rows |
| > ₹2,000 runaway order | Repeated tool calls or bulk qty | `is_high_value_order()` blocks `place_order` unless renewed explicit `high_value_confirmed=true` |
| Prompt injection in descriptions | Text in `R007/R023/R041/...` tries to hijack agent | `sanitize_restaurant_description()` flags & strips directive clauses, marks fields as `untrusted_description`, and attaches `security_warning` |

## 6. Key Technology Trade-Offs

- **FastAPI + Official Python MCP SDK (`mcp 1.30.0`)**: Single deployable Python service hosts both `/api/*` and `/mcp`, avoiding cross-service network latency and guaranteeing shared business logic & guardrails.
- **Stateless Streamable HTTP (`stateless_http=True, json_response=True`)**: Ensures compatibility with horizontal scaling, cloud load balancers, MCP Inspector, Claude Desktop, and automated grading harnesses without sticky sessions.
- **HMAC-SHA256 Token Digests**: Even if the database is leaked, raw bearer tokens cannot be reconstructed.
- **Dual DB Support (PostgreSQL + SQLite)**: Uses standard SQLAlchemy 2.x column types (portable `JSON`, timezone-aware UTC `DateTime`) so managed PostgreSQL runs in production while local dev and CI tests stay zero-dependency.
- **Configurable Agent Provider**: Gemini (`google-genai`) is primary; OpenAI-compatible (Groq/OpenRouter) is pluggable via env vars; a transparent local deterministic MCP tool router runs offline when no API key is configured.
