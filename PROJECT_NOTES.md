# Hackathon submission notes

## Demonstration flow
1. Sign in with `admin / Admin123!`.
2. Show the Overview metrics, charts and low-stock watchlist.
3. Open Products and add a sample product.
4. Record a purchase and show the stock increase.
5. Record a sale and show the stock decrease.
6. Attempt to sell more than available stock; the operation is rejected.
7. Open Reports and download the CSV movement report.
8. Open **AI Assistant** and ask "How many products are available?" /
   "Which products are low in stock?" / "Give me today's sales summary."
   — every figure matches the screens shown earlier (live SQLite, no invented numbers).
9. Tap a suggested chip, show the loading state, then use Clear conversation.
10. Sign out and create/sign in with another user to demonstrate account separation
    (each user gets their own chat history and only their own data).

## Suggested 6-slide presentation
1. Problem statement and project objective
2. Proposed solution and key features
3. Architecture and technology stack
4. Live workflow: products, purchases and sales
5. Dashboard analytics, alerts and reports
6. Testing, GitHub Actions and future improvements

## Before public submission
- Set a private `SIP_JWT_SECRET`.
- Change or remove demo credentials.
- Do not upload `inventory.db`, `inventory_backup.db` or real user data
  (both are gitignored; the backup copy is untracked as of the AI assistant commit).
- Create `.env` from `.env.example` with a real `OPENAI_API_KEY` if you want the
  assistant live during the demo — never commit it.
- Review and run `pytest -q`.
