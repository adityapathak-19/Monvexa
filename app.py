
import json
import logging
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort
)
from flask_wtf.csrf import CSRFProtect
from supabase import create_client

load_dotenv()

app = Flask(__name__)

secret_key = os.getenv("FLASK_SECRET_KEY")
if not secret_key:
    raise RuntimeError("FLASK_SECRET_KEY must be configured in .env")

app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=True,
    PERMANENT_SESSION_LIFETIME=3600 * 8,
    MAX_CONTENT_LENGTH=1 * 1024 * 1024,
)

csrf = CSRFProtect(app)

logging.basicConfig(level=logging.INFO)

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_ANON_KEY")

CATEGORIES = [
    "Food", "Transport", "Shopping", "Education",
    "Bills", "Health", "Entertainment", "Travel", "Other"
]


def supabase_client(token=None):
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError(
            "Configure SUPABASE_URL and SUPABASE_ANON_KEY in .env"
        )

    client = create_client(SUPABASE_URL, SUPABASE_KEY)

    if token:
        client.postgrest.auth(token)

    return client


def db():
    token = session.get("access_token")
    if not token:
        raise PermissionError("Please log in again.")
    return supabase_client(token)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("access_token"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def parse_amount(value):
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Enter a valid amount.")

    if not amount.is_finite() or amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    if amount > Decimal("9999999999.99"):
        raise ValueError("Amount exceeds the allowed limit.")

    return float(amount)


def parse_date(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise ValueError("Enter a valid date.")


def clean_text(value, field, maximum=100):
    value = (value or "").strip()

    if not value:
        raise ValueError(f"{field} is required.")

    if len(value) > maximum:
        raise ValueError(f"{field} must be at most {maximum} characters.")

    return value


def record_id(value):
    try:
        result = int(value)
        if result <= 0:
            raise ValueError
        return result
    except (ValueError, TypeError):
        abort(404)


def handle_db_error(message, exc):
    app.logger.exception("%s: %s", message, exc)
    flash(message, "error")


@app.route("/")
def index():
    return redirect(
        url_for("dashboard")
        if session.get("access_token")
        else url_for("login")
    )


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()

        if not email or len(password) < 8:
            flash("Enter a valid email and a password of at least 8 characters.", "error")
            return render_template("signup.html")

        if len(name) > 100:
            flash("Name must be at most 100 characters.", "error")
            return render_template("signup.html")

        try:
            result = supabase_client().auth.sign_up({
                "email": email,
                "password": password,
                "options": {"data": {"full_name": name}}
            })

            session.clear()

            if result.session:
                session["access_token"] = result.session.access_token
                session["user_email"] = email
                session.permanent = True
                return redirect(url_for("dashboard"))

            flash("Account created. Confirm your email, then log in.", "success")
            return redirect(url_for("login"))

        except Exception as exc:
            handle_db_error("Could not create account.", exc)

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        try:
            result = supabase_client().auth.sign_in_with_password({
                "email": email,
                "password": password
            })

            if not result.session or not result.user:
                raise ValueError("Authentication did not return a session.")

            session.clear()
            session["access_token"] = result.session.access_token
            session["user_email"] = result.user.email
            session.permanent = True

            return redirect(url_for("dashboard"))

        except Exception as exc:
            app.logger.warning("Supabase sign-in failed: %s", exc)
            flash("Login failed. Check your credentials and email confirmation.", "error")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    try:
        client = db()

        expenses = (
            client.table("expenses").select("*")
            .order("spent_on", desc=True).execute().data or []
        )
        incomes = (
            client.table("income").select("*")
            .order("received_on", desc=True).execute().data or []
        )
        budgets = (
            client.table("budgets").select("*")
            .order("category").execute().data or []
        )

        total_expenses = sum(float(x["amount"]) for x in expenses)
        total_income = sum(float(x["amount"]) for x in incomes)

        current_month = date.today().strftime("%Y-%m")
        month_expenses = [
            x for x in expenses
            if str(x["spent_on"]).startswith(current_month)
        ]

        month_total = sum(float(x["amount"]) for x in month_expenses)

        categories = {}
        for item in month_expenses:
            category = item["category"]
            categories[category] = (
                categories.get(category, 0) + float(item["amount"])
            )

        return render_template(
            "dashboard.html",
            expenses=expenses[:8],
            total_expenses=total_expenses,
            total_income=total_income,
            balance=total_income - total_expenses,
            month_total=month_total,
            labels=json.dumps(list(categories.keys())),
            values=json.dumps(list(categories.values())),
            budgets=budgets,
            email=session.get("user_email")
        )

    except Exception as exc:
        handle_db_error("Could not load dashboard. Please try again.", exc)
        return render_template(
            "dashboard.html",
            expenses=[],
            total_expenses=0,
            total_income=0,
            balance=0,
            month_total=0,
            labels="[]",
            values="[]",
            budgets=[],
            email=session.get("user_email")
        )


@app.route("/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    try:
        client = db()

        if request.method == "POST":
            category = clean_text(request.form.get("category"), "Category")
            if category not in CATEGORIES:
                raise ValueError("Choose a valid category.")

            description = (request.form.get("description") or "").strip()
            if len(description) > 180:
                raise ValueError("Description must be at most 180 characters.")

            client.table("expenses").insert({
                "amount": parse_amount(request.form.get("amount")),
                "category": category,
                "description": description,
                "spent_on": parse_date(request.form.get("spent_on"))
            }).execute()

            flash("Expense added successfully.", "success")
            return redirect(url_for("expenses"))

        rows = (
            client.table("expenses").select("*")
            .order("spent_on", desc=True).execute().data or []
        )

        return render_template(
            "expenses.html",
            expenses=rows,
            today=date.today().isoformat(),
            categories=CATEGORIES
        )

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not process expenses.", exc)

    return redirect(url_for("expenses"))


@app.route("/expenses/edit/<expense_id>", methods=["GET", "POST"])
@login_required
def edit_expense(expense_id):
    expense_id = record_id(expense_id)

    try:
        client = db()
        query = client.table("expenses").select("*").eq("id", expense_id)
        result = query.single().execute()
        expense = result.data

        if request.method == "POST":
            category = clean_text(request.form.get("category"), "Category")
            if category not in CATEGORIES:
                raise ValueError("Choose a valid category.")

            description = (request.form.get("description") or "").strip()
            if len(description) > 180:
                raise ValueError("Description is too long.")

            client.table("expenses").update({
                "amount": parse_amount(request.form.get("amount")),
                "category": category,
                "description": description,
                "spent_on": parse_date(request.form.get("spent_on"))
            }).eq("id", expense_id).execute()

            flash("Expense updated.", "success")
            return redirect(url_for("expenses"))

        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES
        )

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not update expense.", exc)

    return redirect(url_for("expenses"))


@app.route("/expenses/delete/<expense_id>", methods=["POST"])
@login_required
def delete_expense(expense_id):
    try:
        db().table("expenses").delete().eq(
            "id", record_id(expense_id)
        ).execute()
        flash("Expense deleted.", "success")
    except Exception as exc:
        handle_db_error("Could not delete expense.", exc)

    return redirect(url_for("expenses"))


@app.route("/income", methods=["GET", "POST"])
@login_required
def income():
    try:
        client = db()

        if request.method == "POST":
            client.table("income").insert({
                "amount": parse_amount(request.form.get("amount")),
                "source": clean_text(request.form.get("source"), "Source"),
                "received_on": parse_date(request.form.get("received_on"))
            }).execute()

            flash("Income added successfully.", "success")
            return redirect(url_for("income"))

        rows = (
            client.table("income").select("*")
            .order("received_on", desc=True).execute().data or []
        )

        return render_template(
            "income.html",
            incomes=rows,
            today=date.today().isoformat()
        )

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not process income.", exc)

    return redirect(url_for("income"))


@app.route("/income/edit/<income_id>", methods=["GET", "POST"])
@login_required
def edit_income(income_id):
    income_id = record_id(income_id)

    try:
        client = db()
        result = (
            client.table("income").select("*")
            .eq("id", income_id).single().execute()
        )
        income_record = result.data

        if request.method == "POST":
            client.table("income").update({
                "amount": parse_amount(request.form.get("amount")),
                "source": clean_text(request.form.get("source"), "Source"),
                "received_on": parse_date(request.form.get("received_on"))
            }).eq("id", income_id).execute()

            flash("Income updated.", "success")
            return redirect(url_for("income"))

        return render_template("edit_income.html", income=income_record)

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not update income.", exc)

    return redirect(url_for("income"))


@app.route("/income/delete/<income_id>", methods=["POST"])
@login_required
def delete_income(income_id):
    try:
        db().table("income").delete().eq(
            "id", record_id(income_id)
        ).execute()
        flash("Income deleted.", "success")
    except Exception as exc:
        handle_db_error("Could not delete income.", exc)

    return redirect(url_for("income"))


@app.route("/budgets", methods=["GET", "POST"])
@login_required
def budgets():
    try:
        client = db()

        if request.method == "POST":
            category = clean_text(request.form.get("category"), "Category")
            if category not in CATEGORIES:
                raise ValueError("Choose a valid category.")

            client.table("budgets").upsert({
                "category": category,
                "monthly_limit": parse_amount(
                    request.form.get("monthly_limit")
                )
            }, on_conflict="user_id,category").execute()

            flash("Budget saved successfully.", "success")
            return redirect(url_for("budgets"))

        # Get all saved budgets
        rows = (
            client.table("budgets").select("*")
            .order("category").execute().data or []
        )

        # Calculate the current month's date range
        today = date.today()
        month_start = today.replace(day=1)

        if today.month == 12:
            next_month = date(today.year + 1, 1, 1)
        else:
            next_month = date(today.year, today.month + 1, 1)

        # Fetch expenses only for the current month
        expenses = (
            client.table("expenses").select("category, amount, spent_on")
            .gte("spent_on", month_start.isoformat())
            .lt("spent_on", next_month.isoformat())
            .execute().data or []
        )

        # Add expenses category-wise
        spending = {}
        for expense in expenses:
            category = expense["category"]
            amount = Decimal(str(expense.get("amount") or 0))
            spending[category] = spending.get(category, Decimal("0")) + amount

        # Calculate remaining amount and percentage for each budget
        budget_details = []

        for budget in rows:
            category = budget["category"]
            limit = Decimal(str(budget["monthly_limit"]))
            spent = spending.get(category, Decimal("0"))
            remaining = limit - spent

            percentage = (
                (spent / limit) * 100 if limit > 0 else Decimal("0")
            )

            budget_details.append({
                "category": category,
                "monthly_limit": limit,
                "spent": spent,
                "remaining": remaining,
                "percentage": round(float(percentage), 1),
                "progress": min(100, max(0, float(percentage))),
                "over_budget": spent > limit
            })

        return render_template(
            "budgets.html",
            budgets=budget_details,
            categories=CATEGORIES
        )

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not process budgets.", exc)

    return redirect(url_for("budgets"))


@app.route("/savings", methods=["GET", "POST"])
@login_required
def savings():
    try:
        client = db()

        if request.method == "POST":
            action = request.form.get("action")

            # Manually withdraw money from the savings wallet.
            if action == "withdraw":
                amount = Decimal(str(
                    parse_amount(request.form.get("amount"))
                ))

                transactions = (
                    client.table("savings_transactions")
                    .select("transaction_type, amount")
                    .execute().data or []
                )

                balance = Decimal("0.00")
                for item in transactions:
                    value = Decimal(str(item["amount"]))
                    if item["transaction_type"] == "deposit":
                        balance += value
                    else:
                        balance -= value

                if amount > balance:
                    raise ValueError(
                        "Withdrawal cannot exceed your available savings."
                    )

                client.table("savings_transactions").insert({
                    "transaction_type": "withdrawal",
                    "amount": float(amount),
                    "description": clean_text(
                        request.form.get("description") or "Manual withdrawal",
                        "Description"
                    )
                }).execute()

                flash("Withdrawal recorded successfully.", "success")
                return redirect(url_for("savings"))

            # Transfer savings from a completed month.
            elif action == "deposit_month":
                month_value = request.form.get("month", "").strip()

                try:
                    month_start = date.fromisoformat(
                        month_value + "-01"
                    )
                except ValueError:
                    raise ValueError("Choose a valid month.")

                today = date.today()
                current_month_start = date(today.year, today.month, 1)

                if month_start >= current_month_start:
                    raise ValueError(
                        "Only completed months can be transferred."
                    )

                if month_start.month == 12:
                    next_month = date(month_start.year + 1, 1, 1)
                else:
                    next_month = date(
                        month_start.year,
                        month_start.month + 1,
                        1
                    )

                existing = (
                    client.table("savings_transactions")
                    .select("id")
                    .eq("transaction_type", "deposit")
                    .eq("reference_month", month_start.isoformat())
                    .limit(1).execute().data or []
                )

                if existing:
                    raise ValueError(
                        "Savings for this month have already been transferred."
                    )

                incomes = (
                    client.table("income").select("amount")
                    .gte("received_on", month_start.isoformat())
                    .lt("received_on", next_month.isoformat())
                    .execute().data or []
                )

                expenses = (
                    client.table("expenses").select("amount")
                    .gte("spent_on", month_start.isoformat())
                    .lt("spent_on", next_month.isoformat())
                    .execute().data or []
                )

                total_income = sum(
                    (Decimal(str(x["amount"])) for x in incomes),
                    Decimal("0.00")
                )
                total_expenses = sum(
                    (Decimal(str(x["amount"])) for x in expenses),
                    Decimal("0.00")
                )

                monthly_savings = total_income - total_expenses

                if monthly_savings <= 0:
                    raise ValueError(
                        "There are no positive savings to transfer for this month."
                    )

                client.table("savings_transactions").insert({
                    "transaction_type": "deposit",
                    "amount": float(monthly_savings),
                    "description": (
                        f"Savings transferred for "
                        f"{month_start.strftime('%B %Y')}"
                    ),
                    "reference_month": month_start.isoformat()
                }).execute()

                flash(
                    f"₹{monthly_savings:,.2f} added to your savings wallet.",
                    "success"
                )
                return redirect(url_for("savings"))

            else:
                raise ValueError("Invalid savings action.")

        # Calculate wallet balance and transaction totals.
        transactions = (
            client.table("savings_transactions")
            .select("*")
            .order("transaction_date", desc=True)
            .order("created_at", desc=True)
            .execute().data or []
        )

        total_deposited = sum(
            (
                Decimal(str(x["amount"]))
                for x in transactions
                if x["transaction_type"] == "deposit"
            ),
            Decimal("0.00")
        )

        total_withdrawn = sum(
            (
                Decimal(str(x["amount"]))
                for x in transactions
                if x["transaction_type"] == "withdrawal"
            ),
            Decimal("0.00")
        )

        balance = total_deposited - total_withdrawn

        # Default month: the previous completed month.
        today = date.today()
        if today.month == 1:
            previous_month = date(today.year - 1, 12, 1)
        else:
            previous_month = date(today.year, today.month - 1, 1)

        return render_template(
            "savings.html",
            transactions=transactions,
            total_deposited=total_deposited,
            total_withdrawn=total_withdrawn,
            balance=balance,
            previous_month=previous_month.strftime("%Y-%m")
        )

    except ValueError as exc:
        flash(str(exc), "error")
    except Exception as exc:
        handle_db_error("Could not process your savings wallet.", exc)

    return redirect(url_for("savings"))
@app.errorhandler(413)
def file_too_large(error):
    flash("The submitted request is too large.", "error")
    return redirect(request.referrer or url_for("dashboard"))


if __name__ == "__main__":
    app.run(
        debug=os.getenv("FLASK_DEBUG") == "1",
        port=int(os.getenv("PORT", "5000"))
    )
