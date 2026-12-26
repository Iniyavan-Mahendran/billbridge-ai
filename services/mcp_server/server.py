"""Read-only FastMCP Server for BillBridge AI.

Exposes verified AP invoice queries to Claude Desktop, Cursor, and enterprise agents
using a scoped BillBridge API key (never exposes write/delete operations).
"""

from __future__ import annotations

import os
from collections import defaultdict
from decimal import Decimal
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.getenv("BILLBRIDGE_API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.getenv("BILLBRIDGE_API_KEY", "")

mcp = FastMCP("billbridge-invoices")


def _headers() -> dict[str, str]:
    if not API_KEY:
        raise RuntimeError("Set BILLBRIDGE_API_KEY before calling BillBridge MCP tools.")
    return {"X-API-Key": API_KEY}


def _fetch_invoices(status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    params: dict[str, Any] = {"limit": limit}
    if status:
        params["status"] = status
    with httpx.Client(timeout=15.0) as client:
        resp = client.get(f"{API_BASE}/api/v1/invoices", headers=_headers(), params=params)
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
def list_invoices(status: str = "", limit: int = 25) -> list[dict[str, Any]]:
    """List processed vendor invoices. Optional status: verified, needs_review, duplicate."""
    rows = _fetch_invoices(status=status or None, limit=min(max(limit, 1), 100))
    return [
        {
            "id": r["id"],
            "vendor": r["vendor_name_raw"],
            "invoice_number": r["invoice_number"],
            "date": r["invoice_date"],
            "currency": r["currency"],
            "total": r["total_amount"],
            "status": r["status"],
            "flag_count": len(r.get("validation_flags", [])),
        }
        for r in rows
    ]


@mcp.tool()
def get_discrepancies() -> list[dict[str, Any]]:
    """Return invoices flagged for math errors, tax-ID issues, or duplicates needing human review."""
    rows = _fetch_invoices(limit=100)
    flagged = [r for r in rows if r["status"] in ("needs_review", "duplicate") or r.get("validation_flags")]
    return [
        {
            "id": r["id"],
            "vendor": r["vendor_name_raw"],
            "invoice_number": r["invoice_number"],
            "total": r["total_amount"],
            "status": r["status"],
            "flags": r.get("validation_flags", []),
        }
        for r in flagged
    ]


@mcp.tool()
def summarize_spend_by_month(currency: str = "USD") -> dict[str, str]:
    """Summarize total verified invoice spend grouped by YYYY-MM for a given ISO currency."""
    rows = _fetch_invoices(limit=200)
    totals: dict[str, Decimal] = defaultdict(Decimal)
    target = currency.upper()
    for r in rows:
        if r.get("currency", "").upper() != target or r.get("is_duplicate"):
            continue
        dt = r.get("invoice_date") or r.get("created_at", "")
        month = dt[:7] if len(dt) >= 7 else "unknown"
        totals[month] += Decimal(str(r.get("total_amount") or "0"))
    return {k: f"{v:.2f}" for k, v in sorted(totals.items())}


@mcp.tool()
def vendor_totals(currency: str = "USD") -> dict[str, str]:
    """Return cumulative spend per vendor (excluding detected duplicates)."""
    rows = _fetch_invoices(limit=200)
    totals: dict[str, Decimal] = defaultdict(Decimal)
    target = currency.upper()
    for r in rows:
        if r.get("currency", "").upper() != target or r.get("is_duplicate"):
            continue
        vendor = r.get("vendor_name_raw") or "Unknown Vendor"
        totals[vendor] += Decimal(str(r.get("total_amount") or "0"))
    return {k: f"{v:.2f}" for k, v in sorted(totals.items(), key=lambda x: x[1], reverse=True)}


if __name__ == "__main__":
    mcp.run()
