# BillBridge AI — Verified Invoice PDF → QuickBooks, Xero, Excel & MCP

> Production-grade micro-SaaS and **Forward Deployed Engineer (FDE)** flagship project: turns messy vendor PDF invoices into mathematically verified, duplicate-checked accounting exports, webhooks, and read-only MCP queries.

## Why This Isn't Just Another OCR Wrapper

Raw LLM extraction fails in real finance workflows because one hallucinated digit breaks ledger reconciliation. BillBridge AI wraps vision models inside **deterministic engineering guardrails**:

- **Multi-provider LLM Router:** Gemini 2.5 Flash primary → OpenAI `gpt-4o-mini` fallback with retries, timeouts, and per-invoice cost/token telemetry.
- **Deterministic Validation Engine:** Checks `qty × unit_price == line_total`, subtotal sum, grand total formula, date sanity, regional tax ID formats (US EIN, EU/UK VAT, Indian GSTIN mod-36 checksum).
- **Agentic Retry-on-Mismatch:** Automatically executes 1 targeted correction pass when arithmetic discrepancies are detected.
- **Duplicate Invoice Protection:** Exact SHA-256 + normalized vendor/number/total collision detection.
- **Accounting-Ready Exports:** QuickBooks Online CSV, Xero CSV, multi-tab Excel (`.xlsx`), formula-safe CSV (`CWE-1236` neutralized), and JSON.
- **Automation & Agent Native:** Read-only **FastMCP server** (`services/mcp_server/`), importable **n8n workflows** (`automations/n8n/`), and signed HMAC **Razorpay** billing behind a pluggable `BillingProvider` interface.

## Repository Structure

```text
billbridge-ai/
├── apps/
│   ├── api/                 # FastAPI + Pydantic v2 + SQLAlchemy (SQLite dev / Postgres+pgvector prod)
│   └── web/                 # Next.js 15 + TypeScript + Tailwind CSS (Vercel-ready)
├── services/
│   └── mcp_server/          # Read-only FastMCP server for Claude Desktop / Cursor / agents
├── automations/
│   └── n8n/                 # Production ingest, dead-letter error handler & daily KPI digest flows
├── eval/
│   ├── golden_set.json      # 10 labeled validation edge cases (US, EU, UK, India GST, math/date traps)
│   └── run_eval.py          # Reproducible CI eval harness
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── ADR/                 # Architecture Decision Records (Python vs Java, Razorpay vs MoR, Guardrails)
│   ├── CASE_STUDY.md
│   ├── DEMO_SCRIPT.md
│   └── PRODUCTION_CHECKLIST.md
├── docker-compose.yml       # Local pgvector + API + Web stack
├── railway.toml / render.yaml
└── .github/workflows/ci.yml
```

## Quick Start (Local)

### Backend (`apps/api`)
```bash
cd apps/api
uv venv && .venv/Scripts/activate   # macOS/Linux: source .venv/bin/activate
uv pip install -r requirements.txt pytest ruff
cp ../../.env.example ../../.env
uvicorn app.main:app --reload --port 8000
```
Open `http://localhost:8000/docs` for interactive OpenAPI/Swagger documentation.

### Frontend (`apps/web`)
```bash
cd apps/web
npm install
npm run dev
```
Open `http://localhost:3000`.

### Tests & Evaluation Harness
```bash
cd apps/api && pytest -v
python eval/run_eval.py --mode deterministic
```

> **Production Deploy:** Follow [docs/PRODUCTION_CHECKLIST.md](docs/PRODUCTION_CHECKLIST.md) for Vercel + Railway/Render + Neon/Supabase (`pgvector`) + Razorpay live rollout.
