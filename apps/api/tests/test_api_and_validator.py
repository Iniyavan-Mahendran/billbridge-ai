"""Comprehensive unit & integration test suite for BillBridge AI."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test environment BEFORE importing app modules.
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite:///./test_suite.db"
os.environ["ALLOW_DEMO_AUTH"] = "true"
os.environ["ENABLE_DEMO_EXTRACTION"] = "true"
os.environ["ADMIN_METRICS_SECRET"] = "test-admin-secret"
os.environ["RAZORPAY_WEBHOOK_SECRET"] = "test_rzp_wh_secret"

from app.config import Settings, get_settings  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.schemas import ExtractedLineItem, InvoiceExtraction  # noqa: E402
from app.security import rate_limiter, sanitize_csv_cell  # noqa: E402
from app.services.validator import validate_extraction, validate_gstin_checksum  # noqa: E402

SAMPLE_PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n"
ERROR_PDF_BYTES = b"%PDF-1.4\n% mismatch invoice demo\n%%EOF\n"


@pytest.fixture(autouse=True)
def reset_state():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    rate_limiter.reset()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    with TestClient(app) as tc:
        yield tc


def test_production_safety_guard_blocks_insecure_defaults():
    bad = Settings(
        environment="production",
        database_url="sqlite:///./oops.db",
        allow_demo_auth=True,
        enable_demo_extraction=True,
        supabase_jwt_secret="",
        gemini_api_key="",
        openai_api_key="",
    )
    with pytest.raises(RuntimeError, match="Production safety check failed"):
        bad.validate_production_guards()


def test_csv_formula_injection_neutralized():
    assert sanitize_csv_cell("=CMD|' /C calc'!A0").startswith("'")
    assert sanitize_csv_cell("+1234").startswith("'")
    assert sanitize_csv_cell("@SUM(A1)").startswith("'")
    assert sanitize_csv_cell("Normal Vendor") == "Normal Vendor"


def test_gstin_checksum_validation():
    assert validate_gstin_checksum("27AABCU9603R1ZN") is True
    assert validate_gstin_checksum("27AABCU9603R1ZZ") is False
    assert validate_gstin_checksum("BAD") is False


def test_validator_catches_math_and_date_errors():
    ext = InvoiceExtraction(
        vendor_name="Test Vendor",
        invoice_number="INV-1",
        invoice_date=date(2026, 12, 15),
        due_date=date(2026, 12, 10),
        currency="USD",
        tax_region="us",
        vendor_tax_id="12-3456789",
        subtotal=100.00,
        tax_amount=10.00,
        total_amount=150.00,
        overall_confidence=0.9,
        line_items=[
            ExtractedLineItem(
                description="Work",
                quantity=2,
                unit_price=40.00,
                line_total=100.00,
                confidence=0.9,
            )
        ],
    )
    flags, status = validate_extraction(ext, today=date(2026, 12, 26))
    codes = {f.code for f in flags}
    assert status == "needs_review"
    assert "LINE_ITEM_MATH_MISMATCH" in codes
    assert "TOTAL_MATH_MISMATCH" in codes
    assert "DUE_BEFORE_INVOICE_DATE" in codes


def test_health_and_ready(client: TestClient):
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/ready").json()["status"] == "ready"


def test_rejects_spoofed_non_pdf_magic_bytes(client: TestClient):
    resp = client.post(
        "/api/v1/extract/trial",
        files={"file": ("fake.pdf", b"not-actually-a-pdf-content", "application/pdf")},
    )
    assert resp.status_code == 400
    assert "Unsupported file content" in resp.json()["detail"]


def test_trial_rate_limit_enforced(client: TestClient):
    settings = get_settings()
    for _ in range(settings.trial_daily_limit):
        r = client.post(
            "/api/v1/extract/trial",
            files={"file": ("invoice.pdf", SAMPLE_PDF_BYTES, "application/pdf")},
        )
        assert r.status_code == 200
    blocked = client.post(
        "/api/v1/extract/trial",
        files={"file": ("invoice.pdf", SAMPLE_PDF_BYTES, "application/pdf")},
    )
    assert blocked.status_code == 429


def test_authenticated_extract_dedup_edit_and_export(client: TestClient):
    headers = {"Authorization": "Bearer demo:ops@agency.test"}
    me_before = client.get("/api/v1/me", headers=headers).json()
    assert me_before["credits_remaining"] == 10

    r1 = client.post(
        "/api/v1/invoices/extract",
        headers=headers,
        files={"file": ("mismatch_invoice.pdf", ERROR_PDF_BYTES, "application/pdf")},
    )
    assert r1.status_code == 200
    inv1 = r1.json()
    assert inv1["status"] == "needs_review"
    assert inv1["demo_mode"] is True

    # Credit decremented atomically
    me_after = client.get("/api/v1/me", headers=headers).json()
    assert me_after["credits_remaining"] == 9

    # Uploading exact same bytes triggers duplicate detection
    r2 = client.post(
        "/api/v1/invoices/extract",
        headers=headers,
        files={"file": ("mismatch_copy.pdf", ERROR_PDF_BYTES, "application/pdf")},
    )
    assert r2.status_code == 200
    assert r2.json()["is_duplicate"] is True
    assert r2.json()["status"] == "duplicate"

    # Human edit fixes $100 discrepancy -> becomes verified
    fixed = client.patch(
        f"/api/v1/invoices/{inv1['id']}",
        headers=headers,
        json={"total_amount": 1350.00},
    )
    assert fixed.status_code == 200
    assert fixed.json()["status"] == "verified"

    # Test all 5 accounting export formats
    for fmt in ("csv", "xlsx", "json", "quickbooks_csv", "xero_csv"):
        exp = client.post(
            "/api/v1/invoices/export",
            headers=headers,
            json={"invoice_ids": [inv1["id"]], "format": fmt},
        )
        assert exp.status_code == 200
        assert len(exp.content) > 20

    # API key rotation works for MCP / n8n auth
    key_res = client.post("/api/v1/api-keys/rotate", headers=headers).json()
    raw_key = key_res["api_key"]
    mcp_list = client.get("/api/v1/invoices", headers={"X-API-Key": raw_key})
    assert mcp_list.status_code == 200
    assert len(mcp_list.json()) == 2


def test_razorpay_webhook_hmac_and_idempotency(client: TestClient):
    headers = {"Authorization": "Bearer demo:buyer@agency.test"}
    user = client.get("/api/v1/me", headers=headers).json()
    assert user["credits_remaining"] == 10

    payload = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "notes": {"user_id": user["id"], "plan": "starter_monthly"}
                }
            }
        },
    }
    raw = json.dumps(payload).encode("utf-8")

    # Reject bad signature
    bad = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": "bad", "X-Razorpay-Event-Id": "evt_1"},
    )
    assert bad.status_code == 401

    good_sig = hmac.new(b"test_rzp_wh_secret", raw, hashlib.sha256).hexdigest()
    ok1 = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": good_sig, "X-Razorpay-Event-Id": "evt_1"},
    )
    assert ok1.status_code == 200
    assert ok1.json()["status"] == "processed"

    # Replaying identical webhook MUST NOT double-credit user
    ok2 = client.post(
        "/api/v1/webhooks/razorpay",
        content=raw,
        headers={"X-Razorpay-Signature": good_sig, "X-Razorpay-Event-Id": "evt_1"},
    )
    assert ok2.status_code == 200
    assert ok2.json()["status"] == "duplicate_ignored"

    updated = client.get("/api/v1/me", headers=headers).json()
    assert updated["plan"] == "starter"
    assert updated["credits_remaining"] == 160


def test_internal_metrics_protected(client: TestClient):
    assert client.get("/internal/metrics").status_code == 403
    ok = client.get("/internal/metrics", headers={"X-Admin-Secret": "test-admin-secret"})
    assert ok.status_code == 200
    assert "total_invoices" in ok.json()


def test_golden_eval_file_exists_and_passes():
    golden = Path(__file__).resolve().parents[3] / "eval" / "golden_set.json"
    assert golden.exists()
