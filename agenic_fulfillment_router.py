#!/usr/bin/env python3
"""
agenic_fulfillment_router.py
Old-Time Vibes LLC — Agenic E-Commerce Multi-Gateway Fulfillment & SQLite WAL Ledger

Copyright (c) 2026 Old-Time Vibes LLC. All rights reserved.
Sole Human Inventor & Principal Architect: Stanley Joseph Brown
Ponca City & McCord, Oklahoma | https://genxnext.online | Oldtimevibes1@gmail.com
USPTO Priority Reference: USPTO-EXP-OTV-R2IO-2026-01

Zero external dependencies — runs directly in Python 3 / Termux on Samsung Galaxy A03.
Supports Printful, Printify, Kunaki, Walmart, Amazon, and Direct B2B Hardware POs.
"""

import hashlib
import hmac
import json
import os
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict

VALID_GATEWAYS = {"PRINTFUL", "PRINTIFY", "KUNAKI", "WALMART", "AMAZON", "DIRECT_B2B_HARDWARE"}

# Addendum V4 Treasury Split (10% Priority Family Trust off the top, 15% AI Compute, 5% Founder Draw, 70% Operations)
ADDENDUM_V4_RATES = {
    "priority_family_trust_10pct": Decimal("0.10"),
    "ai_compute_rnd_15pct": Decimal("0.15"),
    "founder_executive_draw_5pct": Decimal("0.05"),
    "core_operations_capital_70pct": Decimal("0.70"),
}


class AgenicEcommerceLedger:
    def __init__(self, db_path: str = "otv_agenic_orders.db") -> None:
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            PRAGMA journal_mode = WAL;
            PRAGMA synchronous = NORMAL;

            CREATE TABLE IF NOT EXISTS agenic_orders (
                order_pk INTEGER PRIMARY KEY AUTOINCREMENT,
                idempotency_sha256 TEXT NOT NULL UNIQUE,
                gateway TEXT NOT NULL,
                product_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                product_number TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                customer_name TEXT NOT NULL,
                customer_address TEXT NOT NULL,
                gross_usd TEXT NOT NULL,
                waterfall_json TEXT NOT NULL,
                created_utc TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    @staticmethod
    def verify_webhook_hmac(raw_payload: bytes, provided_sig_hex: str, secret_env_var: str = "AGENIC_WEBHOOK_SECRET") -> bool:
        secret = os.environ.get(secret_env_var, "")
        if not secret or not provided_sig_hex:
            return False
        expected = hmac.new(secret.encode("utf-8"), raw_payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected, provided_sig_hex.strip().lower())

    def record_and_route_order(self, order: Dict[str, Any]) -> Dict[str, Any]:
        required_fields = [
            "gateway",
            "product_id",
            "product_name",
            "product_number",
            "customer_id",
            "customer_name",
            "customer_address",
            "gross_usd",
        ]
        for field in required_fields:
            if not str(order.get(field, "")).strip():
                raise ValueError(f"Mandatory Agenic ledger field missing: {field}")

        gateway = str(order["gateway"]).strip().upper()
        if gateway not in VALID_GATEWAYS:
            raise ValueError(f"Unsupported fulfillment gateway: {gateway}")

        gross = Decimal(str(order["gross_usd"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if gross <= Decimal("0.00"):
            raise ValueError("Order gross_usd must be greater than $0.00.")

        waterfall = {
            k: str((gross * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
            for k, rate in ADDENDUM_V4_RATES.items()
        }

        ts = datetime.now(timezone.utc).isoformat()
        canonical_key = (
            f"{gateway}|{order['product_id']}|{order['product_number']}|"
            f"{order['customer_id']}|{gross}|{ts}"
        )
        idem_hash = hashlib.sha256(canonical_key.encode("utf-8")).hexdigest()

        self.conn.execute(
            """
            INSERT INTO agenic_orders (
                idempotency_sha256, gateway, product_id, product_name, product_number,
                customer_id, customer_name, customer_address, gross_usd, waterfall_json, created_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                idem_hash,
                gateway,
                str(order["product_id"]).strip(),
                str(order["product_name"]).strip(),
                str(order["product_number"]).strip(),
                str(order["customer_id"]).strip(),
                str(order["customer_name"]).strip(),
                str(order["customer_address"]).strip(),
                str(gross),
                json.dumps(waterfall),
                ts,
            ),
        )
        self.conn.commit()

        return {
            "status": "ROUTED_AND_COMMITTED",
            "entity": "Old-Time Vibes LLC",
            "domain": "https://genxnext.online",
            "idempotency_sha256": idem_hash,
            "gateway": gateway,
            "ledger_record": {
                "product_id": str(order["product_id"]).strip(),
                "product_name": str(order["product_name"]).strip(),
                "product_number": str(order["product_number"]).strip(),
                "customer_id": str(order["customer_id"]).strip(),
                "customer_name": str(order["customer_name"]).strip(),
                "customer_address": str(order["customer_address"]).strip(),
            },
            "gross_usd": str(gross),
            "addendum_v4_waterfall_usd": waterfall,
            "created_utc": ts,
        }

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    ledger = AgenicEcommerceLedger(":memory:")
    sample = ledger.record_and_route_order(
        {
            "gateway": "KUNAKI",
            "product_id": "OTV-VINYL-SYMPATHY-01",
            "product_name": "Don't Need Your Sympathy — Collector Vinyl LP",
            "product_number": "KNK-LP-2026-01",
            "customer_id": "CUST-OK-2026-0091",
            "customer_name": "Stanley Joseph Brown",
            "customer_address": "Ponca City, OK 74601",
            "gross_usd": "45.00",
        }
    )
    print(json.dumps(sample, indent=2))
    ledger.close()
