from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from app.config import settings

REFERENCE_TIME = datetime.fromisoformat("2026-03-15T09:00:00+00:00")


class DataStore:
    def __init__(self) -> None:
        self.accounts: list[dict[str, Any]] = []
        self.orders: list[dict[str, Any]] = []
        self.tickets: list[dict[str, Any]] = []
        self.cancellations_this_month: dict[str, int] = {}
        self.reference_time = REFERENCE_TIME

    def load(self) -> None:
        data_dir = settings.data_path
        xlsx = data_dir / "ParcelPilot_Assessment_Data.xlsx"
        seed = data_dir / "seed" / "assessment_data.json"

        if xlsx.exists():
            self._load_from_excel(xlsx)
        elif seed.exists():
            payload = json.loads(seed.read_text(encoding="utf-8"))
            self._load_from_dict(payload)
        else:
            raise FileNotFoundError("No assessment data found in data/")

    def _load_from_dict(self, payload: dict[str, Any]) -> None:
        self.accounts = payload.get("accounts", [])
        self.orders = payload.get("orders", [])
        self.tickets = payload.get("tickets", [])
        self.cancellations_this_month = payload.get("cancellations_this_month", {})
        if payload.get("reference_time_utc"):
            self.reference_time = datetime.fromisoformat(
                payload["reference_time_utc"].replace("Z", "+00:00")
            )

    def _load_from_excel(self, path: Path) -> None:
        xl = pd.ExcelFile(path)
        if "README" in xl.sheet_names:
            readme = pd.read_excel(xl, "README")
            for _, row in readme.iterrows():
                if str(row.get("field", "")).lower() == "reference_time_utc":
                    self.reference_time = datetime.fromisoformat(
                        str(row["value"]).replace("Z", "+00:00")
                    )
        self.accounts = pd.read_excel(xl, "accounts").to_dict(orient="records")
        self.orders = pd.read_excel(xl, "orders").to_dict(orient="records")
        self.tickets = pd.read_excel(xl, "tickets").to_dict(orient="records")
        if "cancellations_this_month" in xl.sheet_names:
            canc = pd.read_excel(xl, "cancellations_this_month")
            self.cancellations_this_month = dict(zip(canc["account_id"], canc["count"]))

    def get_account(self, account_id: str) -> dict[str, Any] | None:
        return next((a for a in self.accounts if a["account_id"] == account_id), None)

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        return next((o for o in self.orders if o["order_id"] == order_id), None)

    def get_ticket(self, ticket_id: str) -> dict[str, Any] | None:
        return next((t for t in self.tickets if t["ticket_id"] == ticket_id), None)

    def orders_for_account(self, account_id: str) -> list[dict[str, Any]]:
        return [o for o in self.orders if o["account_id"] == account_id]

    def tickets_for_account(self, account_id: str) -> list[dict[str, Any]]:
        return [t for t in self.tickets if t["account_id"] == account_id]

    def all_tickets(self) -> list[dict[str, Any]]:
        return list(self.tickets)


data_store = DataStore()
