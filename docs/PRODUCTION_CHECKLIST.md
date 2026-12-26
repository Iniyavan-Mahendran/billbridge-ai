# Production Go-Live Checklist — BillBridge AI

> Complete every box BEFORE calling BillBridge AI "live in production."

## 1. Database (Neon or Supabase PostgreSQL 16 + pgvector)
- [ ] Create production Postgres database and enable `pgvector` extension.
- [ ] Run `apps/api/migrations/001_init_pg.sql`.
- [ ] Enable automated daily snapshots / PITR backups.
- [ ] Copy pooled SSL connection string into `DATABASE_URL`.

## 2. Backend API (Railway or Render)
- [ ] Connect GitHub repo; use `railway.toml` or `render.yaml` (`apps/api/Dockerfile`).
- [ ] Set **all** required env vars:
  - `ENVIRONMENT=production`
  - `ALLOW_DEMO_AUTH=false`
  - `ENABLE_DEMO_EXTRACTION=false`
  - `DATABASE_URL=postgresql+psycopg://...`
  - `SUPABASE_JWT_SECRET=...`
  - `GEMINI_API_KEY=...` (set hard monthly budget cap in Google AI Studio!)
  - `OPENAI_API_KEY=...` (fallback; set hard monthly budget cap!)
  - `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`
  - `ADMIN_METRICS_SECRET` (32+ random bytes)
  - `CORS_ORIGINS=https://your-domain.com`
  - `SENTRY_DSN=...`
- [ ] Verify `GET https://api.your-domain.com/ready` returns `{"status":"ready","database":"connected"}`.
- [ ] Verify startup logs show zero boot-guard errors.

## 3. Frontend (Vercel)
- [ ] Import repo, set root directory to `apps/web`.
- [ ] Set `NEXT_PUBLIC_API_URL=https://api.your-domain.com`.
- [ ] Add custom domain + verify HTTPS + check security headers (`vercel.json`).
- [ ] Wire Supabase Auth session token into `localStorage.setItem("bb_token", ...)` (or httpOnly cookie) for `/app` login.

## 4. Payments (Razorpay)
- [ ] Complete Razorpay KYC + request **international card enablement** for USD checkouts.
- [ ] Add webhook endpoint `https://api.your-domain.com/api/v1/webhooks/razorpay` for `payment.captured` & `order.paid`.
- [ ] Run 1 real ₹10/test-mode transaction AND replay the webhook to confirm **no double credit**.
- [ ] Track EU/US sales-tax thresholds; swap `BILLING_PROVIDER` to MoR (Dodo/Paddle) when global volume scales.

## 5. Observability, Automation & Smoke Test
- [ ] Add UptimeRobot monitor on `/health` (5-min ping).
- [ ] Import `automations/n8n/*.json` into n8n and set env vars + Slack/Telegram alerts.
- [ ] Run full incognito smoke test: upload clean PDF, upload mismatched PDF, verify export downloads, verify non-PDF is rejected (`400`), verify rate limit (`429`).
- [ ] Record 3-min demo video and update `docs/CASE_STUDY.md` with **real** live Gemini/GPT-4o-mini golden eval metrics.
