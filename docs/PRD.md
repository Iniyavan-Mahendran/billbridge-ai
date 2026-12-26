# Product Requirements Document — BillBridge AI

- **Target Launch Wedge:** Global English SMBs, freelance studios, bookkeepers, and boutique agencies (USD primary, INR supported).
- **Problem:** Finance/ops teams lose hours weekly keying vendor PDF invoices into QuickBooks/Xero/Excel and catching math mismatches, duplicate bills, and invalid tax IDs.
- **Core Solution:** Upload PDF/PNG/JPG → structured extraction → deterministic math/tax/date/duplicate verification → human review → clean export, webhook, or MCP query.

## MVP Scope (v1.0)
- Zero-login free trial uploader (5/day/IP) on `/` and `/tools/pdf-invoice-to-quickbooks`
- Authenticated AP workspace (`/app`) with atomic credit metering & auto-refund on failed parse
- Gemini 2.5 Flash primary + `gpt-4o-mini` fallback LLM router w/ retry-on-mismatch
- Deterministic validation engine + duplicate detection + inline edit & instant re-validation
- Exports: QuickBooks Online CSV, Xero CSV, Excel `.xlsx`, CSV, JSON (`CWE-1236` safe)
- Razorpay checkout + timing-safe HMAC webhook + idempotent event log (`BillingProvider` ABC)
- Read-only FastMCP server + importable n8n workflows
- Observability: structured JSON logs, `X-Request-ID`, Sentry hook, `/internal/metrics`

## Non-Goals (v1.0)
- Direct two-way QuickBooks/Xero OAuth sync (csv import first to ship in 10 days)
- Multi-seat approval hierarchies / SSO
- Java Spring Boot ERP connector (planned as Week 5 `adapters/` extension)

## Success Metrics
- **Technical:** 100% deterministic error-catch on golden set; ≥92% key-field accuracy on clean PDFs; p95 latency <12s; avg LLM cost ≤\$0.01/invoice.
- **Business:** ≥15% visitor→trial upload rate; ≥5% signup→paid conversion; <5 min support/customer/month.
