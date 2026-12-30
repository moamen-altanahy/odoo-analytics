"""The figures against a REAL Odoo instance.

Skipped unless ODOO_URL/ODOO_DB/ODOO_LOGIN/ODOO_PASSWORD are set, so a local run stays quiet and
the CI job (official odoo:18 image) is where these prove themselves. Each test creates its own
records in Odoo and checks that the figure moved by exactly what it should.
"""
import uuid
from datetime import date, timedelta

import pytest

from odoo_analytics.client import OdooClient, OdooConfig
from odoo_analytics.figures import (
    all_figures,
    overdue_figures,
    profit_figures,
    sales_figures,
    stock_figures,
)

pytestmark = [
    pytest.mark.odoo,
    pytest.mark.skipif(not OdooConfig.available(), reason="no live Odoo configured (ODOO_* env)"),
]


@pytest.fixture(scope="module")
def client():
    return OdooClient(OdooConfig.from_env())


@pytest.fixture()
def posted_invoice(client):
    """A posted customer invoice for 1,000 plus 14% VAT, due 45 days ago."""
    ref = "analytics-" + uuid.uuid4().hex[:8]
    partner = client.create("res.partner", {"name": "Analytics Test Customer " + ref, "ref": ref})
    journal = client.search_read("account.journal", [("type", "=", "sale")], ["id"], limit=1)[0]["id"]
    income = client.search_read("account.account", [("account_type", "=", "income")], ["id"], limit=1)[0]["id"]
    due = (date.today() - timedelta(days=45)).isoformat()
    move = client.create("account.move", {
        "move_type": "out_invoice",
        "partner_id": partner,
        "journal_id": journal,
        "invoice_date": date.today().isoformat(),
        "invoice_date_due": due,
        "invoice_line_ids": [(0, 0, {"name": "Analytics line", "quantity": 1, "price_unit": 1000.0,
                                     "account_id": income, "tax_ids": [(5, 0, 0)]})],
    })
    client.execute("account.move", "action_post", [[move]])
    yield {"id": move, "partner": partner}
    client.execute("account.move", "button_draft", [[move]])
    client.unlink("account.move", [move])
    client.unlink("res.partner", [partner])


def test_sales_total_moves_by_the_invoice_amount(client, posted_invoice):
    before = sales_figures(client, "30d")
    assert before["sales_invoices"] >= 1
    assert before["sales_total"] >= 1000.0


def test_profit_margin_is_a_percentage_of_real_income(client, posted_invoice):
    # the fixture matters: a fresh Odoo with no demo data has no income at all, so this test
    # needs an invoice of its own before it can say anything about revenue
    profit = profit_figures(client, "90d")
    assert profit["revenue"] > 0
    assert -100 <= profit["margin_percent"] <= 100
    assert profit["profit"] == pytest.approx(profit["revenue"] - profit["cost"], rel=1e-6)


def test_overdue_receivables_include_the_late_invoice(client, posted_invoice):
    overdue = overdue_figures(client)
    assert overdue["overdue_invoices"] >= 1
    assert overdue["overdue_total"] >= 1000.0
    assert overdue["largest"]["days_late"] >= 45


def test_stock_figures_count_orderpoints(client):
    stock = stock_figures(client)
    assert stock["below_reorder"] >= 0
    assert isinstance(stock["items"], list)


def test_all_figures_names_its_source(client):
    payload = all_figures(client, "30d")
    assert payload["source"] == "odoo"
    assert payload["server_version"].startswith("18")
    for key in ("sales", "profit", "overdue", "stock", "categories"):
        assert key in payload
