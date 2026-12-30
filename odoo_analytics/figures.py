"""The dashboard's figures, computed from a real Odoo instance.

Every number on the first screen of the ERP analytics dashboard comes from here:
margin, overdue receivables, sales this period, stock below reorder, and the best and
worst product category. Nothing is seeded and nothing is estimated: if Odoo has no data,
the figures are zero and the payload says so.
"""
from __future__ import annotations

from datetime import date, timedelta

from .client import OdooClient

PERIOD_DAYS = {"90d": 90, "30d": 30, "180d": 180, "year": 365}


def _money(value) -> float:
    return round(float(value or 0.0), 2)


def period_bounds(period: str, today: date | None = None):
    today = today or date.today()
    days = PERIOD_DAYS.get(period, 90)
    return today - timedelta(days=days), today


def sales_figures(client: OdooClient, period: str = "90d") -> dict:
    start, end = period_bounds(period)
    invoices = client.search_read(
        "account.move",
        [("move_type", "=", "out_invoice"), ("state", "=", "posted"),
         ("invoice_date", ">=", start.isoformat()), ("invoice_date", "<=", end.isoformat())],
        ["amount_untaxed", "amount_total", "invoice_date"],
    )
    return {
        "period": period,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "sales_total": _money(sum(i["amount_untaxed"] for i in invoices)),
        "sales_invoices": len(invoices),
    }


def profit_figures(client: OdooClient, period: str = "90d") -> dict:
    """Revenue, cost and margin from the posted journal items, not from the invoices' totals."""
    start, end = period_bounds(period)
    lines = client.search_read(
        "account.move.line",
        [("parent_state", "=", "posted"), ("date", ">=", start.isoformat()),
         ("date", "<=", end.isoformat())],
        ["account_id", "balance"],
    )
    accounts = {row["id"]: row for row in client.search_read("account.account", [], ["account_type"])}
    revenue = cost = 0.0
    for line in lines:
        account_type = accounts.get((line.get("account_id") or [None])[0], {}).get("account_type")
        balance = float(line.get("balance") or 0.0)
        if account_type == "income":
            revenue += -balance           # income is a credit balance
        elif account_type in ("expense", "expense_direct_cost"):
            cost += balance
    margin = (revenue - cost) / revenue * 100 if revenue else 0.0
    return {
        "revenue": _money(revenue),
        "cost": _money(cost),
        "profit": _money(revenue - cost),
        "margin_percent": round(margin, 1),
    }


def overdue_figures(client: OdooClient, today: date | None = None) -> dict:
    """Open receivable items whose due date has passed, with the largest single one."""
    today = today or date.today()
    lines = client.search_read(
        "account.move.line",
        [("parent_state", "=", "posted"), ("account_id.account_type", "=", "asset_receivable"),
         ("date_maturity", "<", today.isoformat()), ("reconciled", "=", False)],
        ["amount_residual", "date_maturity", "partner_id", "move_id"],
    )
    total = sum(float(l.get("amount_residual") or 0.0) for l in lines)
    largest = None
    if lines:
        line = max(lines, key=lambda l: float(l.get("amount_residual") or 0.0))
        days_late = (today - date.fromisoformat(str(line["date_maturity"])[:10])).days
        largest = {
            "partner": (line.get("partner_id") or [None, "—"])[1],
            "amount": _money(line.get("amount_residual")),
            "days_late": days_late,
        }
    return {"overdue_total": _money(total), "overdue_invoices": len(lines), "largest": largest}


def stock_figures(client: OdooClient) -> dict:
    """Products whose on-hand is below their reorder point, counted the way Odoo counts them."""
    orderpoints = client.search_read(
        "stock.warehouse.orderpoint", [],
        ["product_id", "product_min_qty", "qty_on_hand", "qty_to_order"],
    )
    below = [o for o in orderpoints if float(o.get("qty_on_hand") or 0) < float(o.get("product_min_qty") or 0)]
    return {
        "below_reorder": len(below),
        "items": [
            {
                "product": (o.get("product_id") or [None, "—"])[1],
                "on_hand": float(o.get("qty_on_hand") or 0),
                "reorder": float(o.get("product_min_qty") or 0),
            }
            for o in below[:10]
        ],
    }


def category_figures(client: OdooClient, period: str = "90d") -> dict:
    """Revenue per product category, so the dashboard can name the best and worst."""
    start, end = period_bounds(period)
    lines = client.search_read(
        "account.move.line",
        [("parent_state", "=", "posted"), ("account_id.account_type", "=", "income"),
         ("date", ">=", start.isoformat()), ("date", "<=", end.isoformat())],
        ["balance", "product_id"],
    )
    by_category: dict[str, float] = {}
    products = {}
    for line in lines:
        product = (line.get("product_id") or [None, None])
        if not product[0]:
            continue
        if product[0] not in products:
            rows = client.read("product.product", [product[0]], ["categ_id"])
            products[product[0]] = (rows[0].get("categ_id") or [None, "Uncategorised"])[1]
        category = products[product[0]]
        by_category[category] = by_category.get(category, 0.0) + -float(line.get("balance") or 0.0)
    ranked = sorted(by_category.items(), key=lambda kv: kv[1], reverse=True)
    return {
        "best": {"category": ranked[0][0], "revenue": _money(ranked[0][1])} if ranked else None,
        "worst": {"category": ranked[-1][0], "revenue": _money(ranked[-1][1])} if ranked else None,
    }


def all_figures(client: OdooClient, period: str = "90d") -> dict:
    """The payload the dashboard's first screen reads, with the source named in it."""
    return {
        "source": "odoo",
        "server_version": client.version().get("server_version"),
        "generated_from": "account.move, account.move.line, stock.warehouse.orderpoint",
        "sales": sales_figures(client, period),
        "profit": profit_figures(client, period),
        "overdue": overdue_figures(client),
        "stock": stock_figures(client),
        "categories": category_figures(client, period),
    }
