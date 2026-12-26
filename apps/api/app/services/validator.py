"""Deterministic financial validation, tax-ID checks, and duplicate detection.

Why this exists (FDE architecture principle):
LLMs are probabilistic; accounting cannot be. Every extraction passes through
deterministic arithmetic, date, tax-ID, and duplicate checks BEFORE hitting
export or ERP systems.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.orm import Session

from app.models import Invoice
from app.schemas import InvoiceExtraction, ValidationFlag

TOLERANCE = Decimal("0.05")
GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}$")
EU_VAT_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{2,12}$")
US_EIN_RE = re.compile(r"^\d{2}-\d{7}$")
GSTIN_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def _d(value: float | Decimal | None) -> Decimal:
    if value is None:
        return Decimal("0.00")
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_vendor_name(name: str | None) -> str:
    if not name:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    cleaned = re.sub(
        r"\b(inc|llc|ltd|limited|corp|corporation|pvt|private|co|company|gmbh|plc)\b",
        "",
        cleaned,
    )
    return re.sub(r"\s+", " ", cleaned).strip()


def validate_gstin_checksum(gstin: str) -> bool:
    """ISO/mod-36 checksum verification for 15-character Indian GSTIN."""
    code = gstin.strip().upper()
    if not GSTIN_RE.match(code):
        return False
    factor = 1
    total = 0
    for ch in code[:-1]:
        digit = GSTIN_ALPHABET.index(ch)
        addend = factor * digit
        factor = 2 if factor == 1 else 1
        addend = (addend // 36) + (addend % 36)
        total += addend
    check_idx = (36 - (total % 36)) % 36
    return code[-1] == GSTIN_ALPHABET[check_idx]


def validate_tax_id(tax_id: str | None, tax_region: str) -> ValidationFlag | None:
    if not tax_id:
        return None
    raw = tax_id.strip().upper()
    if tax_region == "in_gst" or GSTIN_RE.match(raw):
        if not validate_gstin_checksum(raw):
            return ValidationFlag(
                code="INVALID_GSTIN_CHECKSUM",
                severity="error",
                field="vendor_tax_id",
                message=f"GSTIN '{raw}' fails format/mod-36 checksum verification.",
            )
    elif tax_region in ("eu", "uk") and not EU_VAT_RE.match(raw.replace(" ", "")):
        return ValidationFlag(
            code="INVALID_VAT_FORMAT",
            severity="warning",
            field="vendor_tax_id",
            message=f"VAT ID '{raw}' does not match standard country-prefixed format.",
        )
    elif tax_region == "us" and raw and not US_EIN_RE.match(raw):
        return ValidationFlag(
            code="INVALID_EIN_FORMAT",
            severity="warning",
            field="vendor_tax_id",
            message=f"US Tax ID/EIN '{raw}' does not match XX-XXXXXXX format.",
        )
    return None


def validate_extraction(
    extraction: InvoiceExtraction,
    *,
    today: date | None = None,
) -> tuple[list[ValidationFlag], str]:
    """Run all deterministic rules and return (flags, recommended_status)."""
    today = today or date.today()
    flags: list[ValidationFlag] = []

    if not extraction.vendor_name.strip():
        flags.append(
            ValidationFlag(
                code="MISSING_VENDOR_NAME",
                severity="error",
                field="vendor_name",
                message="Vendor name could not be extracted.",
            )
        )
    if not extraction.invoice_number:
        flags.append(
            ValidationFlag(
                code="MISSING_INVOICE_NUMBER",
                severity="warning",
                field="invoice_number",
                message="Invoice number is missing — duplicate matching accuracy is reduced.",
            )
        )

    # 1. Line-item arithmetic checks
    sum_lines = Decimal("0.00")
    for idx, item in enumerate(extraction.line_items, start=1):
        qty = Decimal(str(item.quantity))
        price = _d(item.unit_price)
        line_total = _d(item.line_total)
        expected = (qty * price).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if abs(expected - line_total) > TOLERANCE:
            flags.append(
                ValidationFlag(
                    code="LINE_ITEM_MATH_MISMATCH",
                    severity="error",
                    field=f"line_items[{idx - 1}].line_total",
                    message=(
                        f"Line {idx} ('{item.description[:32]}'): qty ({qty}) x price ({price}) "
                        f"= {expected}, but extracted total is {line_total}."
                    ),
                )
            )
        if item.confidence < 0.7:
            flags.append(
                ValidationFlag(
                    code="LOW_LINE_CONFIDENCE",
                    severity="warning",
                    field=f"line_items[{idx - 1}]",
                    message=f"Line {idx} has low OCR/LLM confidence ({item.confidence:.2f}).",
                )
            )
        sum_lines += line_total

    subtotal = _d(extraction.subtotal)
    tax = _d(extraction.tax_amount)
    discount = _d(extraction.discount_amount)
    total = _d(extraction.total_amount)

    # 2. Subtotal vs line-items sum
    if extraction.line_items and abs(sum_lines - subtotal) > TOLERANCE:
        flags.append(
            ValidationFlag(
                code="SUBTOTAL_MISMATCH",
                severity="error",
                field="subtotal",
                message=f"Sum of line items ({sum_lines}) differs from subtotal ({subtotal}).",
            )
        )

    # 3. Grand total formula check
    expected_total = subtotal + tax - discount
    if abs(expected_total - total) > TOLERANCE:
        flags.append(
            ValidationFlag(
                code="TOTAL_MATH_MISMATCH",
                severity="error",
                field="total_amount",
                message=(
                    f"subtotal ({subtotal}) + tax ({tax}) - discount ({discount}) "
                    f"= {expected_total}, but invoice total is {total}."
                ),
            )
        )

    if total <= Decimal("0.00"):
        flags.append(
            ValidationFlag(
                code="NON_POSITIVE_TOTAL",
                severity="error",
                field="total_amount",
                message=f"Total amount must be positive (got {total}).",
            )
        )

    # 4. Date sanity checks
    if extraction.invoice_date:
        if extraction.invoice_date > today + timedelta(days=7):
            flags.append(
                ValidationFlag(
                    code="FUTURE_INVOICE_DATE",
                    severity="warning",
                    field="invoice_date",
                    message=f"Invoice date {extraction.invoice_date} is in the future.",
                )
            )
        if extraction.due_date and extraction.due_date < extraction.invoice_date:
            flags.append(
                ValidationFlag(
                    code="DUE_BEFORE_INVOICE_DATE",
                    severity="error",
                    field="due_date",
                    message=(
                        f"Due date ({extraction.due_date}) is earlier than "
                        f"invoice date ({extraction.invoice_date})."
                    ),
                )
            )

    # 5. Tax ID check (extensible global + regional rules)
    tax_flag = validate_tax_id(extraction.vendor_tax_id, extraction.tax_region)
    if tax_flag:
        flags.append(tax_flag)

    if extraction.overall_confidence < 0.75:
        flags.append(
            ValidationFlag(
                code="LOW_OVERALL_CONFIDENCE",
                severity="warning",
                field="overall_confidence",
                message=f"Overall extraction confidence ({extraction.overall_confidence:.2f}) is below 0.75.",
            )
        )

    has_error = any(f.severity == "error" for f in flags)
    has_warning = any(f.severity == "warning" for f in flags)
    status = "needs_review" if (has_error or has_warning) else "verified"
    return flags, status


def find_duplicate_invoice(
    db: Session,
    *,
    user_id: str | None,
    file_sha256: str,
    vendor_name: str,
    invoice_number: str | None,
    total_amount: Decimal,
    exclude_invoice_id: str | None = None,
) -> tuple[bool, str | None, str | None]:
    """Detect exact file duplicates or fuzzy vendor+number+amount collisions."""
    if not user_id:
        return False, None, None

    q = db.query(Invoice).filter(Invoice.user_id == user_id)
    if exclude_invoice_id:
        q = q.filter(Invoice.id != exclude_invoice_id)

    exact = q.filter(Invoice.file_sha256 == file_sha256).first()
    if exact:
        return True, exact.id, "Exact file hash matches a previously uploaded invoice."

    if invoice_number:
        norm_vendor = normalize_vendor_name(vendor_name)
        candidates = (
            q.filter(Invoice.invoice_number == invoice_number)
            .filter(Invoice.total_amount == total_amount)
            .all()
        )
        for cand in candidates:
            if normalize_vendor_name(cand.vendor_name_raw) == norm_vendor:
                return (
                    True,
                    cand.id,
                    f"Duplicate invoice '{invoice_number}' for '{vendor_name}' "
                    f"with total {total_amount}.",
                )
    return False, None, None
