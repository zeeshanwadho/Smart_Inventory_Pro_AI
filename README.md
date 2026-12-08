
# 📦 Smart Inventory Pro

### Intelligent Inventory & Stock Management Dashboard — with a built-in AI Assistant

Smart Inventory Pro is a modern inventory management application built with Python, Streamlit and SQLite, now featuring a **fully integrated AI Chat Assistant** that answers questions in natural language using your real inventory records.

## ✨ Features

- Interactive inventory dashboard
- Product management
- Supplier management
- Purchase and sales tracking
- Automatic stock updates
- Low stock alerts
- Inventory analytics
- CSV report exports
- User authentication (JWT sessions)
- SQLite database
- **AI Chat Assistant (OpenAI)** with:
  - Natural-language questions about your own inventory
  - Real data only — every figure is calculated from the database, never invented
  - Suggested-question chips (Inventory Overview, Low Stock, Today's Sales, Best Selling, Stock Recommendations)
  - Multi-turn conversation history, kept separate per user
  - Clear-conversation button and loading indicator
  - Read-only, user-scoped database access — the AI can never modify records or see another user's data

## 🛠️ Technologies

- Python
- Streamlit
- SQLite
- Pandas
- Plotly
- JWT Authentication
- OpenAI Python SDK
- python-dotenv

## 💻 Installation

Clone the repository:

```bash
git clone https://github.com/YOUR_USERNAME/Smart-Inventory-Pro.git
```

Open project folder:

```bash
cd Smart-Inventory-Pro
```

Create virtual environment:

```bash
python -m venv .venv
```

Activate on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

Activate on Ubuntu / macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## 🔑 AI Assistant API key configuration

The chatbot reads its key from the environment — **never from code**. Two
providers are supported; configure whichever you have:

### Option A — OpenAI

1. Copy the example file:

   ```bash
   # Windows
   copy .env.example .env
   # Ubuntu / macOS
   cp .env.example .env
   ```

2. Edit `.env` and set your real key:

   ```env
   OPENAI_API_KEY=sk-your-key-here
   OPENAI_MODEL=gpt-4o-mini   # optional, this is the default
   ```

### Option B — Google Gemini (Google AI Studio)

1. Get a key at https://aistudio.google.com/apikey
2. Edit `.env`:

   ```env
   GEMINI_API_KEY=your-key-here
   GEMINI_MODEL=gemini-3-flash-preview   # optional, this is the default
   AI_PROVIDER=gemini                    # optional — auto-detected from the key
   ```

Notes:

- `.env` is gitignored. Never commit it, and never paste a key into the UI or source files.
- Free-tier Gemini keys allow roughly 20 requests per minute per model; if you
  hit a rate limit, wait a moment and ask again (the chat shows a friendly notice).
- `AI_PROVIDER` forces a provider when both keys are present; otherwise the
  first configured key wins (OpenAI preferred).
- If Google retires a model name, the chat says so and names the replacement —
  update `GEMINI_MODEL` in `.env`.

Without a key the rest of the app works normally; the assistant shows a friendly
"no AI key configured" message in chat and a warning pill on the page.

## 🚀 Run the application

```bash
python -m streamlit run app.py
```

Open:

http://localhost:8501

Demo account (seeded locally): `admin` / `Admin123!`

## 💬 How to use the AI Assistant

1. Sign in.
2. Pick **✦ AI Assistant** in the sidebar navigation.
3. Type a question in the chat box at the bottom, or tap a suggested-question chip.

Example questions that work out of the box:

1. How many products are available?
2. Which products are low in stock?
3. Give me today's sales summary.
4. Which products are out of stock?
5. What are my total inventory purchases?
6. Which products have the highest sales?
7. Show me products that need restocking.
8. What is my current inventory value?
9. How many suppliers are registered?
10. Give me a complete inventory performance summary.

Other useful prompts: *"Which category holds the most stock value?"*,
*"Compare this month's sales with my all-time revenue."*,
*"What should I reorder first?"*

**Clear conversation** (top-right of the page) resets the thread. Chat history
is stored per signed-in user and cleared on logout.

## 🧠 How the AI integration works (security architecture)

- `src/ai_tools.py` — a **read-only, user-scoped query layer**. Every query is
  parameterised SQL run on a SQLite connection opened with `mode=ro`, always
  filtered by the authenticated user's ID. No SQL is ever built from model input.
- `src/ai_assistant.py` — OpenAI **and** Google Gemini integration (Gemini runs
  through Google's OpenAI-compatible endpoint, so both share one tool loop).
  The model receives a **verified data snapshot** (fetched by Python from your
  database) in the system prompt and can call a fixed **whitelist of 12
  read-only tools** (`stock_summary`, `today_sales`, `top_products`, …).
  Unknown tool names are rejected; Gemini tool-round-trip signatures are
  echoed back automatically; transient 5xx/timeouts retry with backoff.
  Keys are read only from `OPENAI_API_KEY` / `GEMINI_API_KEY`.
- `src/ui.py → render_assistant()` — the chat UI: dark navy / violet theme,
  message bubbles, avatars, suggested chips, spinner, clear button.
- Failures are translated into friendly messages: missing key, connection
  failure, rate limit / quota, invalid key, unexpected errors.

## 📁 Project Structure

```text
Smart-Inventory-Pro/
├── app.py                  # entry point + global theme + navigation
├── requirements.txt
├── README.md
├── .env.example            # placeholders only
├── .gitignore
├── .github/workflows/tests.yml
├── src/
│   ├── auth.py             # registration, login, JWT
│   ├── database.py         # schema + demo seed
│   ├── inventory.py        # products, suppliers, movements, metrics
│   ├── ai_tools.py         # read-only, user-scoped DB tools for the AI
│   ├── ai_assistant.py     # OpenAI client, tool loop, error handling
│   └── ui.py               # all page renderers incl. the AI chat
└── tests/
    ├── test_inventory.py   # original tests (unchanged)
    ├── test_ai_tools.py    # DB tool calculations + user isolation
    ├── test_ai_assistant.py# key handling, API failures, tool loop
    └── test_app_ui.py      # full app: login, navigation, chat flow
```

## 🧪 Testing

```bash
python -m pytest -q
```

Coverage includes: low-stock calculations, today's sales totals, inventory
valuation, per-user data isolation on every tool, read-only enforcement,
missing API key handling, API connection/rate-limit failures, the tool-calling
loop, and an end-to-end UI run (login → AI Assistant → suggested question →
clear chat). GitHub Actions runs the same suite on every push.

## 🔧 Troubleshooting

| Symptom | Fix |
|---|---|
| "No AI key configured" in chat | Create `.env` from `.env.example`, add `OPENAI_API_KEY` or `GEMINI_API_KEY`, restart Streamlit. |
| "Could not reach Gemini/OpenAI" | Check your internet connection / proxy, then retry. |
| "rate limit reached or out of quota" | Wait a moment (free-tier Gemini allows ~20 requests/min per model), then retry. |
| "provider is under heavy load" | Transient server error — the app already retried; ask again shortly. |
| "OPENAI_API_KEY … rejected" | Verify the key at platform.openai.com; restart after fixing `.env`. |
| "configured AI model isn't available" | Update `GEMINI_MODEL` / `OPENAI_MODEL` in `.env` — the message names Google's replacement model. |
| Chat answer looks stale after big edits | Numbers are read live from SQLite; ask again — nothing is cached. |
| Port already in use | `python -m streamlit run app.py --server.port 8502` |

## ☁️ Deployment (Streamlit Community Cloud)

The repo is deploy-ready: `zeeshanwadho/Smart_Inventory_Pro_AI`, branch `main`,
entry point `app.py`, and CI green. Keys arrive via Streamlit's secret store
(`src/cloud_secrets.py` loads them into the environment before the assistant
starts), so nothing secret lives in the repo.

1. Go to https://share.streamlit.io and sign in with GitHub.
2. **Create app** → repository `zeeshanwadho/Smart_Inventory_Pro_AI`,
   branch `main`, Main file path `app.py` → **Deploy**.
3. Open **Settings → Secrets** and paste (then Save):

   ```toml
   GEMINI_API_KEY = "your-gemini-key"
   GEMINI_MODEL = "gemini-3-flash-preview"
   AI_PROVIDER = "gemini"
   SIP_JWT_SECRET = "a-long-random-string-just-for-this-deployment"
   ```

   (OpenAI works the same way: `OPENAI_API_KEY` / `OPENAI_MODEL` instead.)

4. Wait for the boot, then open the app URL and sign in.

**Deployment caveats (know before you demo):**

- **SQLite is ephemeral on Streamlit Cloud** — the project directory resets on
  every redeployploy/restart, so the demo seed returns and locally entered rows can
  vanish. Fine for demos; for durable data use a hosted Postgres/SQLite service
  and point `src/database.py` at it.
- The seeded logins (`admin` / `Admin123!`) are public once deployed — change
  them or disable registration before sharing the URL widely.
- Free-tier Gemini keys allow ~20 requests/minute; the chat shows a friendly
  notice if you hit it.
- Local/network run instead? `python -m streamlit run app.py` serves on
  `http://<your-ip>:8501` for anyone on your LAN (Server section of the README).

## 👨‍💻 Developer

Smart Inventory Pro

Educational Project

## 📄 License

For educational and learning purposes.
