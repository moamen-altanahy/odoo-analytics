"""The JSON the ERP analytics dashboard reads, computed live from Odoo.

GET /api/figures?period=90d   the first-screen figures
GET /api/health               whether Odoo is configured and reachable

There is no sample data anywhere in this service: without ODOO_* it answers 503 rather than
inventing numbers, and the dashboard is expected to say it is unavailable.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Query

from .client import OdooClient, OdooConfig, OdooError
from .figures import all_figures

app = FastAPI(title="Odoo analytics", version="1.0.0",
              description="Sales, margin, receivables and stock figures read from a real Odoo instance.")


def _client() -> OdooClient:
    if not OdooConfig.available():
        raise HTTPException(503, "Odoo is not configured: set ODOO_URL, ODOO_DB, ODOO_LOGIN, ODOO_PASSWORD")
    return OdooClient(OdooConfig.from_env())


@app.get("/api/health")
def health():
    configured = OdooConfig.available()
    body = {"status": "ok" if configured else "unconfigured", "odoo_configured": configured}
    if configured:
        try:
            body["odoo_version"] = _client().version().get("server_version")
        except OdooError as exc:
            body.update(status="odoo_unreachable", error=str(exc))
    return body


@app.get("/api/figures")
def figures(period: str = Query("90d", pattern="^(30d|90d|180d|year)$")):
    try:
        return all_figures(_client(), period)
    except OdooError as exc:
        raise HTTPException(502, f"Odoo answered with an error: {exc}")
