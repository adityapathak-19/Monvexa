
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")


def to_decimal(value):
    try:
        return Decimal(str(value or 0)).quantize(
            CENT, rounding=ROUND_HALF_UP
        )
    except (InvalidOperation, ValueError, TypeError):
        return Decimal("0.00")


def get_transaction_date(record):
    for key in (
        "spent_on", "received_on", "date",
        "transaction_date", "created_at"
    ):
        value = record.get(key)

        if not value:
            continue

        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        try:
            return datetime.fromisoformat(
                str(value).replace("Z", "+00:00")
            ).date()
        except (ValueError, TypeError):
            continue

    return None


def filter_transactions(records, month=None, year=None):
    filtered = []

    for record in records:
        transaction_date = get_transaction_date(record)

        if (month is not None or year is not None):
            if transaction_date is None:
                continue

        if month is not None and transaction_date.month != month:
            continue

        if year is not None and transaction_date.year != year:
            continue

        filtered.append(record)

    return filtered


def calculate_total(records):
    return sum(
        (to_decimal(record.get("amount")) for record in records),
        Decimal("0.00")
    ).quantize(CENT)


def calculate_category_breakdown(expenses):
    categories = defaultdict(lambda: Decimal("0.00"))

    for expense in expenses:
        category = str(
            expense.get("category") or "Uncategorised"
        ).strip()

        categories[category] += to_decimal(expense.get("amount"))

    return dict(
        sorted(
            ((name, amount.quantize(CENT))
             for name, amount in categories.items()),
            key=lambda item: item[1],
            reverse=True
        )
    )


def calculate_monthly_trend(expenses, income):
    monthly_data = defaultdict(
        lambda: {
            "income": Decimal("0.00"),
            "expenses": Decimal("0.00")
        }
    )

    for record in income:
        transaction_date = get_transaction_date(record)

        if transaction_date:
            key = transaction_date.strftime("%Y-%m")
            monthly_data[key]["income"] += to_decimal(
                record.get("amount")
            )

    for record in expenses:
        transaction_date = get_transaction_date(record)

        if transaction_date:
            key = transaction_date.strftime("%Y-%m")
            monthly_data[key]["expenses"] += to_decimal(
                record.get("amount")
            )

    result = {}

    for key, values in sorted(monthly_data.items()):
        monthly_income = values["income"].quantize(CENT)
        monthly_expenses = values["expenses"].quantize(CENT)

        result[key] = {
            "income": monthly_income,
            "expenses": monthly_expenses,
            "balance": (
                monthly_income - monthly_expenses
            ).quantize(CENT)
        }

    return result


def calculate_financial_summary(
    expenses, income, month=None, year=None
):
    expenses = filter_transactions(expenses, month, year)
    income = filter_transactions(income, month, year)

    total_expenses = calculate_total(expenses)
    total_income = calculate_total(income)

    balance = (total_income - total_expenses).quantize(CENT)

    savings_rate = (
        balance / total_income * 100
        if total_income > 0
        else Decimal("0.00")
    ).quantize(CENT)

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "balance": balance,
        "savings_rate": savings_rate,
        "transaction_count": len(expenses) + len(income),
        "category_breakdown": calculate_category_breakdown(expenses),
        "monthly_trend": calculate_monthly_trend(expenses, income)
    }
