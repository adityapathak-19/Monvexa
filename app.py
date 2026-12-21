import json
import os
from datetime import date
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash
from supabase import create_client

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "change-this-secret-before-deploying")
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_ANON_KEY")

def supabase_client(token=None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError("Set SUPABASE_URL and SUPABASE_ANON_KEY in your .env file.")
    client = create_client(SUPABASE_URL, SUPABASE_KEY)
    if token:
        client.postgrest.auth(token)
    return client

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("access_token"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def db():
    return supabase_client(session.get("access_token"))

@app.route("/")
def index():
    return redirect(url_for("dashboard" if session.get("access_token") else "login"))

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()
        if not email or len(password) < 6:
            flash("Enter a valid email and a password with at least 6 characters.", "error")
            return render_template("signup.html")
        try:
            result = supabase_client().auth.sign_up({
                "email": email, "password": password,
                "options": {"data": {"full_name": name}}
            })
            if result.session:
                session["access_token"] = result.session.access_token
                session["user_email"] = email
                return redirect(url_for("dashboard"))
            flash("Account created. Check your email to confirm it, then log in.", "success")
            return redirect(url_for("login"))
        except Exception as exc:
            flash(f"Could not create account: {exc}", "error")
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        try:
            result = supabase_client().auth.sign_in_with_password({
                "email": request.form.get("email", "").strip(),
                "password": request.form.get("password", "")
            })
            session["access_token"] = result.session.access_token
            session["user_email"] = result.user.email
            return redirect(url_for("dashboard"))
        except RuntimeError as exc:
            flash(str(exc), "error")
        except Exception as exc:
            app.logger.warning("Supabase sign-in failed: %s", exc)
            flash("Login failed. Check your credentials and email confirmation.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    try:
        client = db()
        expenses = client.table("expenses").select("*").order("spent_on", desc=True).execute().data or []
        incomes = client.table("income").select("*").order("received_on", desc=True).execute().data or []
        total_expenses = sum(float(x["amount"]) for x in expenses)
        total_income = sum(float(x["amount"]) for x in incomes)
        month = date.today().strftime("%Y-%m")
        month_expenses = [x for x in expenses if str(x["spent_on"]).startswith(month)]
        month_total = sum(float(x["amount"]) for x in month_expenses)
        categories = {}
        for item in month_expenses:
            categories[item["category"]] = categories.get(item["category"], 0) + float(item["amount"])
        labels, values = list(categories.keys()), list(categories.values())
        budgets = client.table("budgets").select("*").execute().data or []
        return render_template("dashboard.html", expenses=expenses[:8],
            total_expenses=total_expenses, total_income=total_income,
            balance=total_income-total_expenses, month_total=month_total,
            labels=json.dumps(labels), values=json.dumps(values), budgets=budgets,
            email=session.get("user_email"))
    except Exception as exc:
        flash(f"Could not load dashboard: {exc}", "error")
        return render_template("dashboard.html", expenses=[], total_expenses=0,
            total_income=0, balance=0, month_total=0, labels="[]", values="[]",
            budgets=[], email=session.get("user_email"))

@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    client = db()
    if request.method == "POST":
        try:
            amount = float(request.form["amount"])
            if amount <= 0: raise ValueError("Amount must be greater than zero.")
            client.table("expenses").insert({
                "amount": amount, "category": request.form["category"],
                "description": request.form.get("description", "").strip(),
                "spent_on": request.form["spent_on"]
            }).execute()
            flash("Expense added.", "success")
            return redirect(url_for("expenses"))
        except Exception as exc:
            flash(f"Could not add expense: {exc}", "error")
    rows = client.table("expenses").select("*").order("spent_on", desc=True).execute().data or []
    return render_template("expenses.html", expenses=rows, today=date.today().isoformat())

@app.route("/expenses/delete/<expense_id>", methods=["POST"])
@login_required
def delete_expense(expense_id):
    try:
        db().table("expenses").delete().eq("id", expense_id).execute()
        flash("Expense deleted.", "success")
    except Exception as exc:
        flash(f"Could not delete expense: {exc}", "error")
    return redirect(url_for("expenses"))

@app.route("/income", methods=["GET", "POST"])
@login_required
def income():
    client = db()
    if request.method == "POST":
        try:
            amount = float(request.form["amount"])
            if amount <= 0: raise ValueError("Amount must be greater than zero.")
            client.table("income").insert({
                "amount": amount, "source": request.form["source"],
                "received_on": request.form["received_on"]
            }).execute()
            flash("Income added.", "success")
            return redirect(url_for("income"))
        except Exception as exc:
            flash(f"Could not add income: {exc}", "error")
    rows = client.table("income").select("*").order("received_on", desc=True).execute().data or []
    return render_template("income.html", incomes=rows, today=date.today().isoformat())

@app.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    client = db()
    if request.method == "POST":
        try:
            limit = float(request.form["monthly_limit"])
            if limit <= 0: raise ValueError("Budget must be greater than zero.")
            client.table("budgets").upsert({
                "category": request.form["category"], "monthly_limit": limit
            }, on_conflict="user_id,category").execute()
            flash("Budget saved.", "success")
            return redirect(url_for("budgets"))
        except Exception as exc:
            flash(f"Could not save budget: {exc}", "error")
    rows = client.table("budgets").select("*").order("category").execute().data or []
    return render_template("budgets.html", budgets=rows)

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
