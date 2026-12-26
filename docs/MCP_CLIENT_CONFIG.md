# Connecting External AI Assistants to TwiggyGenie MCP

TwiggyGenie exposes a remote **Streamable HTTP MCP server** at `/mcp` authenticated via a per-user **Bearer token**.

## 1. Obtaining a Bearer Token

### Option A — Automated Evaluation Endpoint (recommended for tests)

```bash
curl -X POST https://<YOUR-BACKEND-HOST>/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500}'
```

Response:
```json
{
  "token": "tge_..."
}
```

### Option B — Registered User Token (UI)
1. Sign up or log in to the TwiggyGenie web app.
2. Open **Settings & MCP** (`/settings`).
3. Click **Generate Token**, copy it immediately (shown once).

## 2. Claude Desktop / Cursor Configuration

Add to your MCP config file (e.g., `claude_desktop_config.json` or `.cursor/mcp.json`):

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://<YOUR-BACKEND-HOST>/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_BEARER_TOKEN>"
      }
    }
  }
}
```

For local testing, replace `https://<YOUR-BACKEND-HOST>/mcp` with `http://localhost:8000/mcp`.

## 3. MCP Inspector Testing

1. Start the Inspector:
   ```bash
   npx @modelcontextprotocol/inspector
   ```
2. Select **Transport Type:** `Streamable HTTP`.
3. Enter **URL:** `http://localhost:8000/mcp` (or deployed URL).
4. Add Header: `Authorization: Bearer <YOUR_BEARER_TOKEN>`.
5. Click **Connect** → verify all 8 tools appear:
   - `search_restaurants`
   - `get_menu`
   - `add_to_cart`
   - `view_cart`
   - `preview_order`
   - `place_order`
   - `track_order`
   - `cancel_order`

## 4. Direct JSON-RPC Smoke Test

```bash
curl -X POST http://localhost:8000/mcp \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```
