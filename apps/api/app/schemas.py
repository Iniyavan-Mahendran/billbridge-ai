"""Strict Pydantic v2 schemas for extraction, validation, API I/O, and billing."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ValidationFlag(BaseModel):
    code: str
    severity: Literal["info", "warning", "error"]
    field: str
    message: str


class ExtractedLineItem(BaseModel):
    description: str
    sku_or_code: str | None = None
    quantity: float = Field(default=1.0, ge=0)
    unit_price: float = 0.0
    tax_rate: float = Field(default=0.0, ge=0, le=100)
    tax_amount: float = 0.0
    line_total: float = 0.0
    confidence: float = Field(default=0.9, ge=0.0, le=1.0)


class InvoiceExtraction(BaseModel):
    """Target structured schema enforced on every LLM response."""

    vendor_name: str = ""
    vendor_tax_id: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    tax_region: Literal["global", "us", "eu", "uk", "in_gst"] = "global"
    subtotal: float = 0.0
    tax_amount: float = 0.0
    discount_amount: float = 0.0
    total_amount: float = 0.0
    line_items: list[ExtractedLineItem] = Field(default_factory=list)
    overall_confidence: float = Field(default=0.9, ge=0.0, le=1.0)


class LineItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    line_order: int
    description: str
    sku_or_code: str | None = None
    quantity: Decimal
    unit_price: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    line_total: Decimal
    confidence: float


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    file_name: str
    status: str
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = "USD"
    vendor_name_raw: str | None = None
    vendor_tax_id: str | None = None
    tax_region: str = "global"
    subtotal: Decimal | None = None
    tax_amount: Decimal | None = None
    discount_amount: Decimal = Decimal("0.00")
    total_amount: Decimal | None = None
    validation_flags: list[ValidationFlag] = Field(default_factory=list)
    confidence_score: float | None = None
    is_duplicate: bool = False
    duplicate_of_id: str | None = None
    demo_mode: bool = False
    llm_model: str | None = None
    llm_tokens_in: int = 0
    llm_tokens_out: int = 0
    llm_cost_usd: Decimal = Decimal("0.000000")
    latency_ms: int = 0
    created_at: datetime
    line_items: list[LineItemOut] = Field(default_factory=list)


class LineItemUpdate(BaseModel):
    description: str
    sku_or_code: str | None = None
    quantity: float = Field(ge=0)
    unit_price: float
    tax_rate: float = Field(default=0.0, ge=0, le=100)
    tax_amount: float = 0.0
    line_total: float


class InvoiceUpdateRequest(BaseModel):
    vendor_name_raw: str | None = None
    vendor_tax_id: str | None = None
    invoice_number: str | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    tax_region: Literal["global", "us", "eu", "uk", "in_gst"] | None = None
    subtotal: float | None = None
    tax_amount: float | None = None
    discount_amount: float | None = None
    total_amount: float | None = None
    line_items: list[LineItemUpdate] | None = None


class ExportRequest(BaseModel):
    invoice_ids: list[str] = Field(min_length=1, max_length=200)
    format: Literal["csv", "xlsx", "json", "quickbooks_csv", "xero_csv"] = "csv"


class CheckoutRequest(BaseModel):
    plan: Literal["credit_pack_100", "starter_monthly", "pro_monthly"]
    currency: Literal["USD", "INR"] = "USD"


class CheckoutResponse(BaseModel):
    provider: str
    order_id: str
    amount_minor: int
    currency: str
    plan: str
    key_id: str | None = None
    demo_mode: bool = False
    compliance_note: str | None = None


class ApiKeyRotateResponse(BaseModel):
    api_key: str
    prefix: str
    note: str = "Store securely. This raw key will not be shown again."


class UserMeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    plan: str
    credits_remaining: int
    monthly_quota: int
    api_key_prefix: str | None = None
    created_at: datetime


class MetricsSnapshot(BaseModel):
    total_users: int
    total_invoices: int
    verified_invoices: int
    needs_review_invoices: int
    duplicate_invoices: int
    failed_invoices: int
    avg_latency_ms: float
    total_llm_cost_usd: float
    avg_cost_per_invoice_usd: float
    billing_events_processed: int
    environment: str
