-- BillBridge AI — Production PostgreSQL 16 + pgvector schema
-- Applied on Neon / Supabase / self-hosted Postgres with pgvector enabled.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS users (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email             TEXT UNIQUE NOT NULL,
    auth_provider_id  TEXT UNIQUE NOT NULL,
    plan              TEXT NOT NULL DEFAULT 'free' CHECK (plan IN ('free', 'starter', 'pro')),
    credits_remaining INT  NOT NULL DEFAULT 10 CHECK (credits_remaining >= 0),
    monthly_quota     INT  NOT NULL DEFAULT 10,
    api_key_hash      TEXT UNIQUE,
    api_key_prefix    TEXT,
    billing_customer_id TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS vendors (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID REFERENCES users(id) ON DELETE CASCADE,
    normalized_name   TEXT NOT NULL,
    tax_id            TEXT,
    name_embedding    vector(768),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_vendors_user_name ON vendors(user_id, normalized_name);

CREATE TABLE IF NOT EXISTS invoices (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID REFERENCES users(id) ON DELETE SET NULL,
    anon_session_hash TEXT,
    vendor_id         UUID REFERENCES vendors(id) ON DELETE SET NULL,
    file_sha256       TEXT NOT NULL,
    file_name         TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'processing'
                        CHECK (status IN ('processing', 'verified', 'needs_review', 'duplicate', 'failed')),
    invoice_number    TEXT,
    invoice_date      DATE,
    due_date          DATE,
    currency          CHAR(3) NOT NULL DEFAULT 'USD',
    vendor_name_raw   TEXT,
    vendor_tax_id     TEXT,
    tax_region        TEXT NOT NULL DEFAULT 'global', -- global | us | eu | uk | in_gst
    subtotal          NUMERIC(14,2),
    tax_amount        NUMERIC(14,2),
    discount_amount   NUMERIC(14,2) DEFAULT 0,
    total_amount      NUMERIC(14,2),
    validation_flags  JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence_score  REAL,
    is_duplicate      BOOLEAN NOT NULL DEFAULT false,
    duplicate_of_id   UUID REFERENCES invoices(id) ON DELETE SET NULL,
    demo_mode         BOOLEAN NOT NULL DEFAULT false,
    raw_extraction    JSONB,
    llm_model         TEXT,
    llm_tokens_in     INT DEFAULT 0,
    llm_tokens_out    INT DEFAULT 0,
    llm_cost_usd      NUMERIC(10,6) DEFAULT 0,
    latency_ms        INT DEFAULT 0,
    file_purged_at    TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_invoices_user_created ON invoices(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_invoices_user_sha ON invoices(user_id, file_sha256);

CREATE TABLE IF NOT EXISTS invoice_line_items (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    invoice_id        UUID NOT NULL REFERENCES invoices(id) ON DELETE CASCADE,
    line_order        INT NOT NULL,
    description       TEXT NOT NULL,
    sku_or_code       TEXT,
    quantity          NUMERIC(12,3) DEFAULT 1,
    unit_price        NUMERIC(14,2) DEFAULT 0,
    tax_rate          NUMERIC(5,2) DEFAULT 0,
    tax_amount        NUMERIC(14,2) DEFAULT 0,
    line_total        NUMERIC(14,2) DEFAULT 0,
    confidence        REAL DEFAULT 0.9
);
CREATE INDEX IF NOT EXISTS idx_line_items_invoice ON invoice_line_items(invoice_id, line_order);

CREATE TABLE IF NOT EXISTS billing_events (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    provider          TEXT NOT NULL,
    provider_event_id TEXT UNIQUE NOT NULL,
    user_id           UUID REFERENCES users(id) ON DELETE SET NULL,
    event_type        TEXT NOT NULL,
    payload           JSONB NOT NULL,
    processed_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS llm_traces (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    request_id        TEXT NOT NULL,
    invoice_id        UUID REFERENCES invoices(id) ON DELETE SET NULL,
    provider          TEXT NOT NULL,
    model             TEXT NOT NULL,
    attempt           INT NOT NULL DEFAULT 1,
    prompt_version    TEXT NOT NULL,
    status            TEXT NOT NULL,
    tokens_in         INT DEFAULT 0,
    tokens_out        INT DEFAULT 0,
    cost_usd          NUMERIC(10,6) DEFAULT 0,
    latency_ms        INT DEFAULT 0,
    error_message     TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_traces_created ON llm_traces(created_at DESC);
