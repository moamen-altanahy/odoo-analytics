# Odoo analytics

The figures behind the ERP analytics dashboard, computed from a real Odoo 18 Community instance.

The dashboard's first screen shows a profit margin, overdue receivables, sales for the period,
stock below its reorder point, and the best and worst product category. This service computes
every one of them from Odoo through its external JSON-RPC API:

| Figure | Where it comes from in Odoo |
|---|---|
| Sales this period | posted `account.move` rows of type `out_invoice`, untaxed total |
| Profit and margin | posted `account.move.line` on income and expense accounts |
| Overdue receivables | open `account.move.line` on receivable accounts, `date_maturity` in the past |
| Stock below reorder | `stock.warehouse.orderpoint` where on hand is under the minimum |
| Best and worst category | posted income lines grouped by product category |

## Run it

```
pip install -r requirements.txt
ODOO_URL=http://127.0.0.1:8069 ODOO_DB=odoo ODOO_LOGIN=admin ODOO_PASSWORD=admin \
  uvicorn odoo_analytics.api:app --port 8090
```

`GET /api/figures?period=90d` returns the payload; `GET /api/health` reports whether Odoo is
configured and reachable. Without `ODOO_*` the service answers 503: there is no sample data in
this codebase, by design.

## The snapshot the public demo reads

```
python -m odoo_analytics.cli --period 90d --out snapshot.json
```

The snapshot carries `snapshot_taken_at`, `source: "odoo"` and the Odoo server version, so a
reader can tell it was exported from a real instance at a particular moment. The public demo
reads that file and says so; it is not connected to a running Odoo.

## Recorded run

[`docs/odoo-sync (4).mp4`](<docs/odoo-sync (4).mp4>) - the figures read from a local Odoo 18 with the
Egyptian chart, test data only.

## Tests

`pytest -m odoo` runs against a live instance and skips without `ODOO_*`. The CI job starts the
official `odoo:18.0` image on a Postgres service, initialises accounting, sales and stock, and
then runs those tests, so the proof travels with the repository:

https://github.com/moamen-altanahy/odoo-analytics/actions
