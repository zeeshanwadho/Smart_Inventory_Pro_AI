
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

## 🔑 OpenAI API key configuration (AI Assistant)

The chatbot reads its key from the environment — **never from code**.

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

3. `.env` is gitignored. Never commit it, and never paste a key into the UI or source files.

Without a key the rest of the app works normally; the assistant shows a friendly
"OPENAI_API_KEY is not set" message in chat and a warning pill on the page.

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
- `src/ai_assistant.py` — OpenAI integration. The model receives a **verified
  data snapshot** (fetched by Python from your database) in the system prompt
  and can call a fixed **whitelist of 12 read-only tools**
  (`stock_summary`, `today_sales`, `top_products`, …). Unknown tool names are
  rejected. The API key is read only from `OPENAI_API_KEY`.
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
| "OPENAI_API_KEY is not set" in chat | Create `.env` from `.env.example`, add your key, restart Streamlit. |
| "Could not reach OpenAI" | Check your internet connection / proxy, then retry. |
| "OpenAI rate limit reached" | Wait a moment, or check your OpenAI usage and billing. |
| "OpenAI rejected the API key" | Verify the key at platform.openai.com; restart after fixing `.env`. |
| "OPENAI_MODEL names a model…" error | Set `OPENAI_MODEL` to a model your account can use (e.g. `gpt-4o-mini`). |
| Chat answer looks stale after big edits | Numbers are read live from SQLite; ask again — nothing is cached. |
| Port already in use | `python -m streamlit run app.py --server.port 8502` |

## 👨‍💻 Developer

Smart Inventory Pro

Educational Project

## 📄 License

For educational and learning purposes.
