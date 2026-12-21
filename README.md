# SpendWise — Personal Expense Tracker

A Flask + Supabase full-stack expense tracker with authentication, income/expense records, monthly budget setup, and a spending chart.

## Requirements
- Python 3.10+
- A Supabase project

## Setup
1. Create a Supabase project at https://supabase.com.
2. Open **SQL Editor**, paste the contents of `schema.sql`, and run it.
3. In **Authentication → Providers → Email**, enable email/password sign-in. For easier local testing, you may turn off email confirmation; otherwise confirm the signup email before logging in.
4. Copy `.env.example` to `.env` and fill in the project URL and anon/publishable key from **Project Settings → API**. Never put the `service_role` key in this app.
5. Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate
   # macOS/Linux:
   source .venv/bin/activate
   ```
6. Install and run:
   ```bash
   pip install -r requirements.txt
   python -m flask --app app run --debug
   ```
7. Open http://127.0.0.1:5000 and create an account.

## Production server

Install dependencies with `pip install -r requirements.txt`, then start the app
with `gunicorn --bind 0.0.0.0:$PORT app:app`. Configure `SUPABASE_URL`,
`SUPABASE_ANON_KEY`, and a strong `FLASK_SECRET_KEY` as environment variables
in the hosting platform. Do not enable Flask debug mode in production.

## Security notes
- Row Level Security (RLS) is enabled on all user data tables. Policies restrict each user to rows whose `user_id` matches their Supabase Auth identity.
- The Flask app forwards the signed-in user's access token to PostgREST. It does not use the service-role key.
- Set a long random `FLASK_SECRET_KEY` and `FLASK_DEBUG=0` in production. Serve behind HTTPS.
- This is a learning-project baseline. Before public production use, add CSRF protection, secure cookie settings, rate limiting, robust refresh-token handling, and stronger server-side validation.

## Features
- Email/password sign-up and login
- Add and delete expenses
- Add income
- Dashboard totals and category doughnut chart
- Create/update monthly category budgets
- User-specific database access through Supabase RLS
