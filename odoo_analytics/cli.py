"""Write the dashboard's snapshot file from a real Odoo instance.

The public demo reads a snapshot, so this is how the snapshot is produced. The snapshot names
its own source and the moment it was taken, so a reader can tell it is not live.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

from .client import OdooClient, OdooConfig
from .figures import all_figures


def main():
    parser = argparse.ArgumentParser(description="Export the dashboard figures from Odoo")
    parser.add_argument("--period", default="90d")
    parser.add_argument("--out", default="snapshot.json")
    args = parser.parse_args()
    if not OdooConfig.available():
        raise SystemExit("set ODOO_URL, ODOO_DB, ODOO_LOGIN and ODOO_PASSWORD first")
    payload = all_figures(OdooClient(OdooConfig.from_env()), args.period)
    payload["snapshot_taken_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
