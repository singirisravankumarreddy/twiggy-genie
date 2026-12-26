# Deployment Guide — TwiggyGenie

Deploy TwiggyGenie so the live link and `/mcp` endpoint work independently of your laptop (and stay online through the challenge window).

## 1. Database — Managed PostgreSQL (Neon or Supabase free tier)

1. Create a free PostgreSQL database on [Neon](https://neon.tech) or [Supabase](https://supabase.com).
2. Copy the connection string and normalize it with the `psycopg` v3 driver:
   ```
   postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require
   ```
   *(The backend also auto-normalizes `postgres://` and `postgresql://` URLs at runtime.)*

## 2. Backend & MCP Server — Render / Railway / Fly.io

### Option A: Render (Blueprint included)
1. Push `twiggy-genie/` to a **public GitHub repository**.
2. On Render: **New → Blueprint** and select `backend/render.yaml` (or **New Web Service** with root dir `backend`).
3. Build command: `pip install -r requirements.txt`
4. Start command: `alembic upgrade head && uvicorn app.main:asgi_app --host 0.0.0.0 --port $PORT`
5. Set environment variables:
   - `APP_ENV=production`
   - `DATABASE_URL=<your-neon-or-supabase-url>`
   - `SECRET_KEY=<random-64-char-string>`
   - `GEMINI_API_KEY=<your-google-ai-studio-key>`
   - `GEMINI_MODEL=gemini-2.5-flash`
   - `ALLOWED_ORIGINS=https://<your-vercel-app>.vercel.app`
   - `PUBLIC_BACKEND_URL=https://<your-render-app>.onrender.com`
   - `ENABLE_ORDER_SIMULATOR=true`
6. Note: Include the `data/` folder in the repo so auto-seeding imports all 120 restaurants and 3,000 dishes automatically on first startup. (Or run `python scripts/import_dataset.py` manually once.)

### Option B: Docker
```bash
docker compose up --build
```

## 3. Frontend — Vercel

1. On Vercel: **Add New Project** → import the GitHub repo.
2. Set **Root Directory** to `frontend`.
3. Add environment variables:
   - `NEXT_PUBLIC_API_URL=https://<your-render-app>.onrender.com`
   - `NEXT_PUBLIC_MCP_URL=https://<your-render-app>.onrender.com/mcp`
4. Deploy! Verify in an **incognito browser window** that:
   - Landing page loads restaurants from the live backend.
   - Sign up / login works.
   - Genie Chat streams replies + tool traces.
   - Preview & confirmation flow places an order and live SSE tracking updates.
   - `POST https://<backend>/api/eval/token` returns `{"token": "..."}`.
   - `POST https://<backend>/mcp` lists all 8 tools with that Bearer token.
