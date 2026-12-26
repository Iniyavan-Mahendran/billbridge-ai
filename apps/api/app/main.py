"""BillBridge AI — Production FastAPI Application."""

from __future__ import annotations

import hmac
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal

import sentry_sdk
from fastapi import Depends, FastAPI, File, Header, HTTPException, Query, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db, init_db
from app.logging_utils import configure_logging, request_id_ctx
from app.models import BillingEvent, Invoice, InvoiceLineItem, LLMTrace, User
from app.schemas import (
    ApiKeyRotateResponse,
    CheckoutRequest,
    CheckoutResponse,
    ExportRequest,
    InvoiceExtraction,
    InvoiceOut,
    InvoiceUpdateRequest,
    MetricsSnapshot,
    UserMeOut,
)
from app.security import (
    detect_allowed_file_type,
    generate_api_key,
    get_client_ip,
    get_current_user,
    hash_value,
    rate_limiter,
)
from app.services.billing import PLAN_CATALOG, get_billing_provider
from app.services.exporters import build_export
from app.services.llm_router import LLMRouter
from app.services.validator import find_duplicate_invoice, validate_extraction

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.validate_production_guards()
    if settings.sentry_dsn:
        sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.environment, traces_sample_rate=0.1)
    init_db()
    logger.info("BillBridge AI API booted", extra={"extra_fields": {"env": settings.environment}})
    yield


app = FastAPI(
    title="BillBridge AI API",
    version="1.0.0",
    description="Invoice PDF Extraction, Deterministic Validation, Reconciliation & Accounting Export API.",
    lifespan=lifespan,
)

settings_boot = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings_boot.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Content-Disposition"],
)


@app.middleware("http")
async def request_context_and_security_headers(request: Request, call_next):
    req_id = request.headers.get("x-request-id") or str(uuid.uuid4())
    token = request_id_ctx.set(req_id)
    start = time.perf_counter()
    try:
        response: Response = await call_next(request)
    except Exception:
        logger.exception("Unhandled server exception")
        response = JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": req_id},
        )
    finally:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        request_id_ctx.reset(token)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
    return response


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    return {"status": "ok", "service": "billbridge-api"}


@app.get("/ready", tags=["ops"])
def ready(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


@app.get("/api/v1/me", response_model=UserMeOut, tags=["users"])
def get_me(user: User = Depends(get_current_user)) -> User:
    return user


@app.post("/api/v1/api-keys/rotate", response_model=ApiKeyRotateResponse, tags=["users"])
def rotate_api_key(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    raw, key_hash, prefix = generate_api_key()
    user.api_key_hash = key_hash
    user.api_key_prefix = prefix
    db.commit()
    return ApiKeyRotateResponse(api_key=raw, prefix=prefix)


async def _run_extraction_pipeline(
    *,
    db: Session,
    settings: Settings,
    file_bytes: bytes,
    filename: str,
    user: User | None,
    anon_hash: str | None,
) -> Invoice:
    if len(file_bytes) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File exceeds 10 MB maximum upload size.")

    mime_type = detect_allowed_file_type(file_bytes, filename)
    file_sha = hash_value(file_bytes.hex())
    router = LLMRouter(settings)
    req_id = request_id_ctx.get()

    result = await router.extract(
        file_bytes=file_bytes,
        mime_type=mime_type,
        filename=filename,
        max_pages=settings.trial_max_pages if user is None else 5,
    )
    flags, status = validate_extraction(result.extraction)

    # Targeted agentic retry-on-mismatch (live models only; max 1 extra pass).
    math_errors = [f for f in flags if f.code in ("TOTAL_MATH_MISMATCH", "SUBTOTAL_MISMATCH")]
    trace_attempts = [(1, result)]
    if math_errors and not result.demo_mode:
        hint = "Re-check subtotal, tax, discount, and line totals carefully: " + "; ".join(
            f.message for f in math_errors
        )
        retry_res = await router.extract(
            file_bytes=file_bytes,
            mime_type=mime_type,
            filename=filename,
            max_pages=5,
            extra_hint=hint,
        )
        retry_flags, retry_status = validate_extraction(retry_res.extraction)
        trace_attempts.append((2, retry_res))
        if len([f for f in retry_flags if f.severity == "error"]) < len(
            [f for f in flags if f.severity == "error"]
        ):
            result, flags, status = retry_res, retry_flags, retry_status

    ext = result.extraction
    is_dup, dup_id, dup_msg = find_duplicate_invoice(
        db,
        user_id=user.id if user else None,
        file_sha256=file_sha,
        vendor_name=ext.vendor_name,
        invoice_number=ext.invoice_number,
        total_amount=Decimal(f"{ext.total_amount:.2f}"),
    )
    flag_dicts = [f.model_dump() for f in flags]
    if is_dup and dup_msg:
        flag_dicts.append(
            {
                "code": "DUPLICATE_INVOICE",
                "severity": "warning",
                "field": "invoice_number",
                "message": dup_msg,
            }
        )
        status = "duplicate"

    total_tokens_in = sum(r.tokens_in for _, r in trace_attempts)
    total_tokens_out = sum(r.tokens_out for _, r in trace_attempts)
    total_cost = sum((r.cost_usd for _, r in trace_attempts), Decimal("0.000000"))
    total_latency = sum(r.latency_ms for _, r in trace_attempts)

    invoice = Invoice(
        user_id=user.id if user else None,
        anon_session_hash=anon_hash,
        file_sha256=file_sha,
        file_name=filename[:255],
        status=status,
        invoice_number=ext.invoice_number,
        invoice_date=ext.invoice_date,
        due_date=ext.due_date,
        currency=ext.currency.upper()[:3],
        vendor_name_raw=ext.vendor_name,
        vendor_tax_id=ext.vendor_tax_id,
        tax_region=ext.tax_region,
        subtotal=Decimal(f"{ext.subtotal:.2f}"),
        tax_amount=Decimal(f"{ext.tax_amount:.2f}"),
        discount_amount=Decimal(f"{ext.discount_amount:.2f}"),
        total_amount=Decimal(f"{ext.total_amount:.2f}"),
        validation_flags=flag_dicts,
        confidence_score=ext.overall_confidence,
        is_duplicate=is_dup,
        duplicate_of_id=dup_id,
        demo_mode=result.demo_mode,
        raw_extraction=result.raw_json,
        llm_model=result.model,
        llm_tokens_in=total_tokens_in,
        llm_tokens_out=total_tokens_out,
        llm_cost_usd=total_cost,
        latency_ms=total_latency,
        # Privacy by default: raw uploaded bytes are NEVER persisted to disk.
        file_purged_at=datetime.now(UTC),
    )
    db.add(invoice)
    db.flush()

    for idx, li in enumerate(ext.line_items, start=1):
        db.add(
            InvoiceLineItem(
                invoice_id=invoice.id,
                line_order=idx,
                description=li.description,
                sku_or_code=li.sku_or_code,
                quantity=Decimal(str(li.quantity)),
                unit_price=Decimal(f"{li.unit_price:.2f}"),
                tax_rate=Decimal(f"{li.tax_rate:.2f}"),
                tax_amount=Decimal(f"{li.tax_amount:.2f}"),
                line_total=Decimal(f"{li.line_total:.2f}"),
                confidence=li.confidence,
            )
        )

    for attempt_num, trace_res in trace_attempts:
        db.add(
            LLMTrace(
                request_id=req_id,
                invoice_id=invoice.id,
                provider=trace_res.provider,
                model=trace_res.model,
                attempt=attempt_num,
                prompt_version=settings.prompt_version,
                status="ok",
                tokens_in=trace_res.tokens_in,
                tokens_out=trace_res.tokens_out,
                cost_usd=trace_res.cost_usd,
                latency_ms=trace_res.latency_ms,
            )
        )

    db.commit()
    db.refresh(invoice)
    return invoice


@app.post("/api/v1/extract/trial", response_model=InvoiceOut, tags=["invoices"])
async def extract_trial(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    ip = get_client_ip(request)
    rate_limiter.check(f"trial:{ip}", limit=settings.trial_daily_limit, window_seconds=86400)
    data = await file.read()
    return await _run_extraction_pipeline(
        db=db,
        settings=settings,
        file_bytes=data,
        filename=file.filename or "invoice.pdf",
        user=None,
        anon_hash=hash_value(ip),
    )


@app.post("/api/v1/invoices/extract", response_model=InvoiceOut, tags=["invoices"])
async def extract_authenticated(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    # Atomic credit decrement guard (prevents race-condition overdrafts).
    updated = (
        db.query(User)
        .filter(User.id == user.id, User.credits_remaining > 0)
        .update({User.credits_remaining: User.credits_remaining - 1}, synchronize_session="fetch")
    )
    if updated == 0:
        raise HTTPException(
            status_code=402,
            detail="Invoice quota exhausted. Upgrade your plan or purchase a 100-invoice credit pack.",
        )
    db.commit()

    data = await file.read()
    try:
        return await _run_extraction_pipeline(
            db=db,
            settings=settings,
            file_bytes=data,
            filename=file.filename or "invoice.pdf",
            user=user,
            anon_hash=None,
        )
    except Exception:
        # Refund credit on extraction failure so customers are never billed for failed parses.
        db.query(User).filter(User.id == user.id).update(
            {User.credits_remaining: User.credits_remaining + 1}
        )
        db.commit()
        raise


@app.get("/api/v1/invoices", response_model=list[InvoiceOut], tags=["invoices"])
def list_invoices(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Invoice).filter(Invoice.user_id == user.id)
    if status_filter:
        q = q.filter(Invoice.status == status_filter)
    return q.order_by(Invoice.created_at.desc()).offset(offset).limit(limit).all()


@app.get("/api/v1/invoices/{invoice_id}", response_model=InvoiceOut, tags=["invoices"])
def get_invoice(invoice_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.user_id == user.id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    return inv


@app.patch("/api/v1/invoices/{invoice_id}", response_model=InvoiceOut, tags=["invoices"])
def update_invoice(
    invoice_id: str,
    payload: InvoiceUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.user_id == user.id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")

    for field in (
        "vendor_name_raw", "vendor_tax_id", "invoice_number", "invoice_date",
        "due_date", "currency", "tax_region",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(inv, field, val)
    for num_field in ("subtotal", "tax_amount", "discount_amount", "total_amount"):
        val = getattr(payload, num_field)
        if val is not None:
            setattr(inv, num_field, Decimal(f"{val:.2f}"))

    if payload.line_items is not None:
        db.query(InvoiceLineItem).filter(InvoiceLineItem.invoice_id == inv.id).delete()
        for idx, li in enumerate(payload.line_items, start=1):
            db.add(
                InvoiceLineItem(
                    invoice_id=inv.id,
                    line_order=idx,
                    description=li.description,
                    sku_or_code=li.sku_or_code,
                    quantity=Decimal(str(li.quantity)),
                    unit_price=Decimal(f"{li.unit_price:.2f}"),
                    tax_rate=Decimal(f"{li.tax_rate:.2f}"),
                    tax_amount=Decimal(f"{li.tax_amount:.2f}"),
                    line_total=Decimal(f"{li.line_total:.2f}"),
                    confidence=1.0,  # Human-verified edit
                )
            )
        db.flush()
        db.refresh(inv)

    # Re-run deterministic validator instantly after human review edits.
    ext = InvoiceExtraction(
        vendor_name=inv.vendor_name_raw or "",
        vendor_tax_id=inv.vendor_tax_id,
        invoice_number=inv.invoice_number,
        invoice_date=inv.invoice_date,
        due_date=inv.due_date,
        currency=inv.currency,
        tax_region=inv.tax_region,  # type: ignore[arg-type]
        subtotal=float(inv.subtotal or 0),
        tax_amount=float(inv.tax_amount or 0),
        discount_amount=float(inv.discount_amount or 0),
        total_amount=float(inv.total_amount or 0),
        overall_confidence=1.0,
        line_items=[
            {
                "description": li.description,
                "sku_or_code": li.sku_or_code,
                "quantity": float(li.quantity),
                "unit_price": float(li.unit_price),
                "tax_rate": float(li.tax_rate),
                "tax_amount": float(li.tax_amount),
                "line_total": float(li.line_total),
                "confidence": 1.0,
            }
            for li in inv.line_items
        ],
    )
    flags, status = validate_extraction(ext)
    inv.validation_flags = [f.model_dump() for f in flags]
    inv.status = "duplicate" if inv.is_duplicate else status
    inv.confidence_score = 1.0
    db.commit()
    db.refresh(inv)
    return inv


@app.delete("/api/v1/invoices/{invoice_id}", status_code=204, tags=["invoices"])
def delete_invoice(invoice_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    inv = db.query(Invoice).filter(Invoice.id == invoice_id, Invoice.user_id == user.id).first()
    if not inv:
        raise HTTPException(status_code=404, detail="Invoice not found.")
    db.delete(inv)
    db.commit()
    return Response(status_code=204)


@app.post("/api/v1/invoices/export", tags=["exports"])
def export_invoices(
    payload: ExportRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invoices = (
        db.query(Invoice)
        .filter(Invoice.user_id == user.id, Invoice.id.in_(payload.invoice_ids))
        .order_by(Invoice.created_at.desc())
        .all()
    )
    if not invoices:
        raise HTTPException(status_code=404, detail="No matching invoices found.")
    file_bytes, media_type, filename = build_export(invoices, payload.format)
    return Response(
        content=file_bytes,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.post("/api/v1/billing/checkout", response_model=CheckoutResponse, tags=["billing"])
async def create_checkout(
    payload: CheckoutRequest,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
):
    provider = get_billing_provider(settings)
    return await provider.create_checkout(
        user_id=user.id,
        email=user.email,
        plan=payload.plan,
        currency=payload.currency,
    )


@app.post("/api/v1/webhooks/razorpay", tags=["billing"])
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None),
    x_razorpay_event_id: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    body = await request.body()
    provider = get_billing_provider(settings)
    if not provider.verify_webhook(body, x_razorpay_signature or ""):
        raise HTTPException(status_code=401, detail="Invalid Razorpay webhook signature.")

    data = json.loads(body.decode("utf-8"))
    event_type = data.get("event", "unknown")
    event_id = x_razorpay_event_id or f"{event_type}:{hash_value(body.hex())}"

    # Strict idempotency check prevents double-crediting on webhook retries.
    if db.query(BillingEvent).filter(BillingEvent.provider_event_id == event_id).first():
        return {"status": "duplicate_ignored", "event_id": event_id}

    notes = (
        data.get("payload", {})
        .get("payment", {})
        .get("entity", {})
        .get("notes", {})
    )
    user_id = notes.get("user_id")
    plan_key = notes.get("plan")
    user = db.query(User).filter(User.id == user_id).first() if user_id else None

    if user and event_type in ("payment.captured", "order.paid") and plan_key in PLAN_CATALOG:
        spec = PLAN_CATALOG[plan_key]
        user.credits_remaining += int(spec["credits"])
        if spec["monthly_quota"] is not None:
            user.plan = spec["plan"]
            user.monthly_quota = int(spec["monthly_quota"])

    db.add(
        BillingEvent(
            provider="razorpay",
            provider_event_id=event_id,
            user_id=user.id if user else None,
            event_type=event_type,
            payload=data,
        )
    )
    db.commit()
    return {"status": "processed", "event_id": event_id}


@app.get("/internal/metrics", response_model=MetricsSnapshot, tags=["ops"])
def internal_metrics(
    x_admin_secret: str | None = Header(default=None),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    if not x_admin_secret or not hmac.compare_digest(x_admin_secret, settings.admin_metrics_secret):
        raise HTTPException(status_code=403, detail="Forbidden.")

    total_users = db.query(func.count(User.id)).scalar() or 0
    total_invoices = db.query(func.count(Invoice.id)).scalar() or 0
    verified = db.query(func.count(Invoice.id)).filter(Invoice.status == "verified").scalar() or 0
    review = db.query(func.count(Invoice.id)).filter(Invoice.status == "needs_review").scalar() or 0
    dups = db.query(func.count(Invoice.id)).filter(Invoice.is_duplicate.is_(True)).scalar() or 0
    failed = db.query(func.count(Invoice.id)).filter(Invoice.status == "failed").scalar() or 0
    avg_lat = float(db.query(func.avg(Invoice.latency_ms)).scalar() or 0.0)
    total_cost = float(db.query(func.sum(LLMTrace.cost_usd)).scalar() or 0.0)
    billing_count = db.query(func.count(BillingEvent.id)).scalar() or 0

    return MetricsSnapshot(
        total_users=total_users,
        total_invoices=total_invoices,
        verified_invoices=verified,
        needs_review_invoices=review,
        duplicate_invoices=dups,
        failed_invoices=failed,
        avg_latency_ms=round(avg_lat, 2),
        total_llm_cost_usd=round(total_cost, 6),
        avg_cost_per_invoice_usd=round(total_cost / total_invoices, 6) if total_invoices else 0.0,
        billing_events_processed=billing_count,
        environment=settings.environment,
    )
