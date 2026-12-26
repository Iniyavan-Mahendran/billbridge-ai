# FDE Case Study — BillBridge AI

## Business Problem
SMBs, bookkeepers, and agencies receive vendor PDF invoices in dozens of inconsistent layouts. Manual entry into QuickBooks/Xero wastes hours weekly and misses duplicate bills or vendor billing errors, while legacy SaaS parsers cost \$41–\$159+/month.

## Solution Delivered
A production-architected AP verification pipeline combining:
- **Frontend:** Next.js 15 + TypeScript + Tailwind zero-login free utility + authenticated AP dashboard.
- **Backend:** FastAPI + Pydantic v2 + PostgreSQL 16 (`pgvector`-ready) with fail-fast production guards.
- **AI + Guardrails:** Gemini 2.5 Flash primary / `gpt-4o-mini` fallback + deterministic math/tax/duplicate checks + 1-pass retry-on-mismatch.
- **Ecosystem:** QuickBooks/Xero/Excel exports, read-only FastMCP server, importable n8n workflows, Razorpay billing with HMAC idempotency.

## Measured Results *(update after live golden-PDF run)*
- **Deterministic Validation Harness:** *(see `python eval/run_eval.py --mode deterministic` output)*
- **Avg Cost / Invoice (projected):** ~\$0.001–\$0.005 on Gemini 2.5 Flash (~80%+ gross margin at \$15/mo for 150 invoices).
- **Zero-Retention Security:** Raw invoice bytes purged immediately after in-memory extraction; CSV formula injection neutralized.

## Stakeholder Takeaway
*"Instead of trusting AI blindly with accounting data, BillBridge AI pairs fast vision models with deterministic audit rules, human-in-the-loop review flags, and cost/latency telemetry so teams save hours without introducing ledger errors."*
