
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

        if month is not None or year is not None:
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
            (
                (name, amount.quantize(CENT))
                for name, amount in categories.items()
            ),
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


def previous_month(year, month):
    if month == 1:
        return year - 1, 12

    return year, month - 1


def calculate_monthly_analysis(
    expenses, income, months=6, reference_date=None
):
    """
    Generate monthly financial insights for the last N months.

    Includes:
    - Monthly income, expenses and balance
    - Monthly savings rate
    - Highest spending category
    - Category-wise spending
    - Spending change compared with the previous month
    """

    if not isinstance(months, int) or months < 1:
        raise ValueError("months must be a positive integer.")

    today = reference_date or date.today()

    if isinstance(today, datetime):
        today = today.date()

    if not isinstance(today, date):
        raise ValueError("reference_date must be a date.")

    monthly_data = defaultdict(
        lambda: {
            "income": Decimal("0.00"),
            "expenses": Decimal("0.00"),
            "categories": defaultdict(
                lambda: Decimal("0.00")
            )
        }
    )

    # Aggregate income
    for record in income:
        transaction_date = get_transaction_date(record)

        if transaction_date:
            key = transaction_date.strftime("%Y-%m")
            monthly_data[key]["income"] += to_decimal(
                record.get("amount")
            )

    # Aggregate expenses and categories
    for record in expenses:
        transaction_date = get_transaction_date(record)

        if transaction_date:
            key = transaction_date.strftime("%Y-%m")
            amount = to_decimal(record.get("amount"))

            monthly_data[key]["expenses"] += amount

            category = str(
                record.get("category") or "Uncategorised"
            ).strip()

            monthly_data[key]["categories"][category] += amount

    # Generate month keys, including months without transactions.
    start_year = today.year
    start_month = today.month

    for _ in range(months):
        start_year, start_month = previous_month(
            start_year, start_month
        )

    month_keys = []
    year = start_year
    month = start_month

    for _ in range(months + 1):
        month_keys.append(f"{year:04d}-{month:02d}")

        if month == 12:
            year += 1
            month = 1
        else:
            month += 1

    # Build monthly reports.
    results = []

    for index in range(1, len(month_keys)):
        key = month_keys[index]
        previous_key = month_keys[index - 1]

        values = monthly_data[key]
        previous_values = monthly_data[previous_key]

        monthly_income = values["income"].quantize(CENT)
        monthly_expenses = values["expenses"].quantize(CENT)

        balance = (
            monthly_income - monthly_expenses
        ).quantize(CENT)

        savings_rate = (
            balance / monthly_income * 100
            if monthly_income > 0
            else Decimal("0.00")
        ).quantize(CENT)

        categories = {
            name: amount.quantize(CENT)
            for name, amount in values["categories"].items()
        }

        categories = dict(
            sorted(
                categories.items(),
                key=lambda item: item[1],
                reverse=True
            )
        )

        highest_category = (
            max(categories, key=categories.get)
            if categories else None
        )

        previous_expenses = previous_values["expenses"]
        expense_change = None

        if previous_expenses > 0:
            expense_change = (
                (monthly_expenses - previous_expenses)
                / previous_expenses * 100
            ).quantize(CENT)

            if monthly_expenses > previous_expenses:
                spending_direction = "increased"
            elif monthly_expenses < previous_expenses:
                spending_direction = "decreased"
            else:
                spending_direction = "unchanged"

        elif monthly_expenses > 0:
            spending_direction = "new"
        else:
            spending_direction = "unchanged"
            expense_change = Decimal("0.00")

        month_date = date.fromisoformat(key + "-01")

        results.append({
            "month": key,
            "label": month_date.strftime("%b %Y"),
            "income": monthly_income,
            "expenses": monthly_expenses,
            "balance": balance,
            "savings_rate": savings_rate,
            "transaction_count": sum(
                1 for record in expenses
                if get_transaction_date(record)
                and get_transaction_date(record).strftime("%Y-%m") == key
            ) + sum(
                1 for record in income
                if get_transaction_date(record)
                and get_transaction_date(record).strftime("%Y-%m") == key
            ),
            "category_breakdown": categories,
            "highest_spending_category": highest_category,
            "expense_change_percent": expense_change,
            "spending_direction": spending_direction
        })

    return results


def calculate_financial_summary(
    expenses, income, month=None, year=None
):
    expenses = filter_transactions(expenses, month, year)
    income = filter_transactions(income, month, year)

    total_expenses = calculate_total(expenses)
    total_income = calculate_total(income)

    balance = (
        total_income - total_expenses
    ).quantize(CENT)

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
