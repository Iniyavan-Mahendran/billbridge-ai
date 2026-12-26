"""Export generators for Global SMB accounting workflows (CSV, QuickBooks, Xero, Excel, JSON)."""

from __future__ import annotations

import csv
import io
import json
from typing import Literal

from openpyxl import Workbook
from openpyxl.styles import Font

from app.models import Invoice
from app.security import sanitize_csv_cell

ExportFormat = Literal["csv", "xlsx", "json", "quickbooks_csv", "xero_csv"]


def _invoice_row(inv: Invoice) -> list[str]:
    return [
        sanitize_csv_cell(inv.invoice_number or ""),
        sanitize_csv_cell(inv.invoice_date.isoformat() if inv.invoice_date else ""),
        sanitize_csv_cell(inv.due_date.isoformat() if inv.due_date else ""),
        sanitize_csv_cell(inv.vendor_name_raw or ""),
        sanitize_csv_cell(inv.vendor_tax_id or ""),
        sanitize_csv_cell(inv.currency),
        sanitize_csv_cell(inv.subtotal),
        sanitize_csv_cell(inv.tax_amount),
        sanitize_csv_cell(inv.discount_amount),
        sanitize_csv_cell(inv.total_amount),
        sanitize_csv_cell(inv.status),
        sanitize_csv_cell("YES" if inv.is_duplicate else "NO"),
        sanitize_csv_cell(len(inv.validation_flags or [])),
    ]


def build_export(invoices: list[Invoice], fmt: ExportFormat) -> tuple[bytes, str, str]:
    """Return (file_bytes, media_type, filename)."""
    if fmt == "json":
        payload = [
            {
                "id": inv.id,
                "invoice_number": inv.invoice_number,
                "invoice_date": inv.invoice_date.isoformat() if inv.invoice_date else None,
                "due_date": inv.due_date.isoformat() if inv.due_date else None,
                "vendor_name": inv.vendor_name_raw,
                "vendor_tax_id": inv.vendor_tax_id,
                "currency": inv.currency,
                "subtotal": str(inv.subtotal),
                "tax_amount": str(inv.tax_amount),
                "discount_amount": str(inv.discount_amount),
                "total_amount": str(inv.total_amount),
                "status": inv.status,
                "is_duplicate": inv.is_duplicate,
                "validation_flags": inv.validation_flags or [],
                "line_items": [
                    {
                        "description": li.description,
                        "sku_or_code": li.sku_or_code,
                        "quantity": str(li.quantity),
                        "unit_price": str(li.unit_price),
                        "tax_rate": str(li.tax_rate),
                        "tax_amount": str(li.tax_amount),
                        "line_total": str(li.line_total),
                    }
                    for li in inv.line_items
                ],
            }
            for inv in invoices
        ]
        return json.dumps(payload, indent=2).encode("utf-8"), "application/json", "billbridge_invoices.json"

    if fmt == "quickbooks_csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "*BillNo", "*Supplier", "*BillDate", "DueDate", "Currency",
            "*Category", "Description", "*Amount", "TaxAmount", "Memo",
        ])
        for inv in invoices:
            if inv.line_items:
                for li in inv.line_items:
                    writer.writerow([
                        sanitize_csv_cell(inv.invoice_number or inv.id[:8]),
                        sanitize_csv_cell(inv.vendor_name_raw or "Unknown Vendor"),
                        sanitize_csv_cell(inv.invoice_date.isoformat() if inv.invoice_date else ""),
                        sanitize_csv_cell(inv.due_date.isoformat() if inv.due_date else ""),
                        sanitize_csv_cell(inv.currency),
                        "Accounts Payable",
                        sanitize_csv_cell(li.description),
                        sanitize_csv_cell(li.line_total),
                        sanitize_csv_cell(li.tax_amount),
                        sanitize_csv_cell(f"Status: {inv.status}"),
                    ])
            else:
                writer.writerow([
                    sanitize_csv_cell(inv.invoice_number or inv.id[:8]),
                    sanitize_csv_cell(inv.vendor_name_raw or "Unknown Vendor"),
                    sanitize_csv_cell(inv.invoice_date.isoformat() if inv.invoice_date else ""),
                    sanitize_csv_cell(inv.due_date.isoformat() if inv.due_date else ""),
                    sanitize_csv_cell(inv.currency),
                    "Accounts Payable",
                    "Invoice Total",
                    sanitize_csv_cell(inv.total_amount),
                    sanitize_csv_cell(inv.tax_amount),
                    sanitize_csv_cell(f"Status: {inv.status}"),
                ])
        return buf.getvalue().encode("utf-8"), "text/csv", "billbridge_quickbooks.csv"

    if fmt == "xero_csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "*ContactName", "*InvoiceNumber", "*InvoiceDate", "*DueDate", "Currency",
            "*Description", "*Quantity", "*UnitAmount", "*AccountCode", "*TaxType",
        ])
        for inv in invoices:
            items = inv.line_items or []
            if not items:
                writer.writerow([
                    sanitize_csv_cell(inv.vendor_name_raw or "Unknown"),
                    sanitize_csv_cell(inv.invoice_number or inv.id[:8]),
                    sanitize_csv_cell(inv.invoice_date.isoformat() if inv.invoice_date else ""),
                    sanitize_csv_cell(inv.due_date.isoformat() if inv.due_date else ""),
                    sanitize_csv_cell(inv.currency),
                    "Invoice Total",
                    "1",
                    sanitize_csv_cell(inv.total_amount),
                    "400",
                    "Tax on Purchases" if (inv.tax_amount or 0) > 0 else "Tax Exempt",
                ])
            for li in items:
                writer.writerow([
                    sanitize_csv_cell(inv.vendor_name_raw or "Unknown"),
                    sanitize_csv_cell(inv.invoice_number or inv.id[:8]),
                    sanitize_csv_cell(inv.invoice_date.isoformat() if inv.invoice_date else ""),
                    sanitize_csv_cell(inv.due_date.isoformat() if inv.due_date else ""),
                    sanitize_csv_cell(inv.currency),
                    sanitize_csv_cell(li.description),
                    sanitize_csv_cell(li.quantity),
                    sanitize_csv_cell(li.unit_price),
                    "400",
                    "Tax on Purchases" if (li.tax_amount or 0) > 0 else "Tax Exempt",
                ])
        return buf.getvalue().encode("utf-8"), "text/csv", "billbridge_xero.csv"

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Invoices"
        headers = [
            "Invoice #", "Invoice Date", "Due Date", "Vendor", "Tax ID",
            "Currency", "Subtotal", "Tax", "Discount", "Total",
            "Status", "Duplicate", "Flag Count",
        ]
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for inv in invoices:
            ws.append(_invoice_row(inv))

        ws_lines = wb.create_sheet("Line Items")
        line_headers = [
            "Invoice #", "Vendor", "Description", "SKU/Code",
            "Qty", "Unit Price", "Tax Rate %", "Tax Amount", "Line Total",
        ]
        ws_lines.append(line_headers)
        for cell in ws_lines[1]:
            cell.font = Font(bold=True)
        for inv in invoices:
            for li in inv.line_items:
                ws_lines.append([
                    sanitize_csv_cell(inv.invoice_number or ""),
                    sanitize_csv_cell(inv.vendor_name_raw or ""),
                    sanitize_csv_cell(li.description),
                    sanitize_csv_cell(li.sku_or_code or ""),
                    sanitize_csv_cell(li.quantity),
                    sanitize_csv_cell(li.unit_price),
                    sanitize_csv_cell(li.tax_rate),
                    sanitize_csv_cell(li.tax_amount),
                    sanitize_csv_cell(li.line_total),
                ])

        out = io.BytesIO()
        wb.save(out)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "billbridge_invoices.xlsx",
        )

    # Default: standard CSV
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "Invoice #", "Invoice Date", "Due Date", "Vendor", "Tax ID",
        "Currency", "Subtotal", "Tax", "Discount", "Total",
        "Status", "Duplicate", "Flag Count",
    ])
    for inv in invoices:
        writer.writerow(_invoice_row(inv))
    return buf.getvalue().encode("utf-8"), "text/csv", "billbridge_invoices.csv"
