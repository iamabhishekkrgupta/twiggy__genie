# Twiggy Genie — AI Food Ordering over MCP

Submission for **India AI Open — Round 2 (AI Engineer: Build)**.


BY - Abhishek Kumar Gupta

Twiggy Genie is a full-stack AI food-ordering platform built with **FastAPI**, **SQLite**, **Streamable HTTP MCP**, and **Google Gemini** (`google-genai`). It combines a commerce backend, an authenticated remote MCP server, safety guardrails, and an interactive web storefront with a voice-enabled AI assistant.

---

## Live Deployment
- **Web App & Storefront:** https://twiggy-genie-caqk.vercel.app/
- **MCP Endpoint (Streamable HTTP):** https://twiggy-genie-caqk.vercel.app/mcp
- **Repository:** https://github.com/iamabhishekkrgupta/twiggy__genie

---

## Architecture Overview
1. **Twiggy Commerce API (`commerce.py`, `database.py`)**
   - SQLite-backed catalogue seeded from `data/restaurants.json` and `data/dishes.json` (120 restaurants, 3,000 dishes across 6 Indian cities: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
   - Distance-based ETA calculation (Haversine travel time + prep time), closed-restaurant enforcement, single-restaurant cart constraint, and a time-driven order lifecycle (`placed` → `preparing` → `out_for_delivery` → `delivered` / `cancelled`).
2. **Authenticated MCP Server (`mcp_server.py`)**
   - Remote Streamable HTTP MCP server mounted at `/mcp` with per-user Bearer token authentication (`mcp_auth_middleware` in `main.py`).
   - Exposes 8 typed tools: `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
3. **Genie AI Agent & Guardrails (`agent.py`, `guardrails.py`)**
   - Multi-turn Gemini agent (`gemini-3.5-flash-lite` / `gemini-3.5-flash`) with English & Hinglish support, clarifying questions on ambiguous requests, and mandatory order confirmation (`preview_order` → `place_order`).
   - **Safety Guardrails:**
     - **Dietary & Allergen Isolation:** Enforces `veg` / `egg` / `nonveg` rules and normalizes allergen aliases (`peanuts`→`peanut`, `milk`→`dairy`, `nuts`→`tree_nut`, `soya`→`soy`, etc.).
     - **Prompt Injection Defense:** Strips hidden instruction patterns from restaurant/dish descriptions via `sanitize_text()`.
     - **High-Value Order Protection:** Requires explicit second confirmation (`high_value_confirmed=True`) for orders above ₹2,000.
4. **Web App (`static/index.html`)**
   - Regional storefront catalog with live filters, user auth (`Sign Up` / `Log In` / Guest Session), profile & allergen preferences, live cart panel, voice input, and visible AI tool-call traces.

---

## Getting a Test Bearer Token
Automated tests and MCP clients can create an isolated user with a custom dietary/allergen profile:

```bash
curl -X POST https://twiggy-genie-caqk.vercel.app/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}'
```

Use the returned token in the `Authorization: Bearer <token>` header for `/api/*` and `/mcp` requests.

---

## Connecting an MCP Client
Point any Streamable HTTP-compatible MCP client (e.g. Claude Desktop, Cursor, or MCP Inspector) to:

- **URL:** `https://twiggy-genie-caqk.vercel.app/mcp`
- **Headers:**
  ```json
  {
    "Authorization": "Bearer <your_twg_token>"
  }
  ```

---

## Local Setup & Running

### 1. Install Dependencies
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### 2. Set Environment Variables
```bash
# Windows (PowerShell):
$env:GEMINI_API_KEY="your_gemini_api_key"

# macOS/Linux:
export GEMINI_API_KEY="your_gemini_api_key"
```

### 3. Start the Server
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```
Open http://localhost:8000 in your browser.

---

## Running Tests & Evaluations

### Unit & Integration Tests
```bash
pytest test_twiggy.py -v
```

### Agent Evaluation Suite
Start the local server on port `8000`, then run:
```bash
python evals.py
```
`evals.py` replays scenarios from `data/intents.json` against `/api/eval/token` and `/api/chat`, reporting pass rates, guardrail violations, tool-call counts, and latency.

---

## Project Structure
```text
├── main.py            # FastAPI app, auth/catalog/cart/order/chat routes & MCP middleware
├── mcp_server.py      # FastMCP server with 8 typed commerce tools (/mcp)
├── agent.py           # Gemini agent loop, system prompt, and tool bindings
├── commerce.py        # Restaurant search, menu, cart, preview, order & ETA logic
├── guardrails.py      # Allergen normalization, prompt injection sanitizer, ₹2000 threshold
├── database.py        # SQLite schema, JSON seeding, and signed/DB token auth
├── evals.py           # Reproducible evaluation runner using data/intents.json
├── test_twiggy.py     # Pytest test suite (auth, isolation, commerce, guardrails, MCP)
├── static/index.html  # Frontend storefront & Genie AI chat UI
├── data/              # Seed datasets (restaurants.json, dishes.json, intents.json)
├── requirements.txt   # Python dependencies
└── vercel.json        # Vercel Python serverless configuration
```
