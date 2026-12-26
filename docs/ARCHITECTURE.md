# System Architecture — BillBridge AI

```mermaid
flowchart TB
    Web["Next.js 15 Frontend (Vercel)"] --> API["FastAPI Backend (Railway/Render Docker)"]
    N8N["n8n Email/Drive Ingest"] --> API
    MCP["FastMCP Server (Read-Only API Key)"] --> API
    API --> Router["LLMRouter (Gemini 2.5 Flash -> GPT-4o-mini)"]
    Router --> Val["Deterministic Math / Tax / Date Validator"]
    Val -- "Math mismatch" --> Router
    Val --> DB[("Neon / Supabase PostgreSQL 16 + pgvector")]
    API --> Exp["Export Engine (QuickBooks / Xero / XLSX / CSV / JSON)"]
    RZP["Razorpay Webhook (HMAC-SHA256)"] --> API
    API --> Obs["JSON Logs + Sentry + /internal/metrics"]
```

## Security & Reliability Controls
1. **Production Boot Guard:** `Settings.validate_production_guards()` aborts startup if `ENVIRONMENT=production` with demo auth, demo extraction, SQLite, missing JWT secret, missing LLM key, or default admin secret.
2. **Magic-Byte Upload Validation:** Accepts only verified PDF/PNG/JPEG headers; 10 MB hard limit; raw file bytes never stored on disk.
3. **Atomic Metering:** Credits decrement with `WHERE credits_remaining > 0` before LLM execution and refund automatically if extraction raises.
4. **Webhook Idempotency:** Every Razorpay event persists `provider_event_id` with a `UNIQUE` constraint before crediting.
5. **CSV Formula Neutralization:** All exported cells sanitize leading `=`, `+`, `-`, `@`, `\t`, `\r` (`CWE-1236`).
