export default function CaseStudyPage() {
  return (
    <article className="mx-auto max-w-4xl space-y-10 px-6 py-14">
      <header className="border-b border-border pb-8">
        <p className="text-sm font-medium text-accent">Forward Deployed Engineering Case Study</p>
        <h1 className="mt-2 text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
          How BillBridge AI Turns Fragile LLM OCR Into a Deterministic AP Verification Pipeline
        </h1>
        <p className="mt-3 text-base leading-relaxed text-muted">
          Raw vision-LLM wrappers break in accounting because hallucinating a single digit ruins ledger
          reconciliation. BillBridge AI wraps multi-modal extraction inside strict Pydantic v2 schemas,
          deterministic math & tax rules, targeted retry-on-mismatch, duplicate checks, observability, and MCP.
        </p>
      </header>

      <section className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        {[
          { label: "Primary Model", value: "Gemini 2.5 Flash" },
          { label: "Fallback Model", value: "GPT-4o-mini" },
          { label: "Math Catch Rule", value: "100% Deterministic" },
          { label: "File Retention", value: "0 hrs (In-Memory)" },
        ].map((m) => (
          <div key={m.label} className="rounded-xl border border-border bg-surface p-4">
            <p className="text-xs text-muted">{m.label}</p>
            <p className="mt-1 text-base font-semibold text-ink">{m.value}</p>
          </div>
        ))}
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-semibold text-ink">Key Architectural Decisions</h2>
        <div className="space-y-3 text-sm leading-relaxed text-muted">
          <p>
            <strong className="text-ink">ADR-001 (Python FastAPI + Future Java/Spring Adapter):</strong>{" "}
            Rapid AI prototyping and PDF/vision orchestration live in FastAPI; enterprise ERP/webhook
            connectors can attach as a Java 21 / Spring Boot adapter without coupling AI latency to core APIs.
          </p>
          <p>
            <strong className="text-ink">ADR-002 (Pluggable BillingProvider):</strong>{" "}
            Razorpay handles checkout with HMAC-SHA256 timing-safe webhook verification and strict event
            idempotency inside Postgres. Billing is abstracted so a global Merchant of Record (Dodo/Paddle)
            drops in as EU/US volume scales.
          </p>
          <p>
            <strong className="text-ink">ADR-003 (Hybrid Deterministic Guardrails + Retry Loop):</strong>{" "}
            Every extraction verifies <code>qty × unit_price</code>, subtotal sum, grand total formula,
            date ordering, and tax ID format/checksum. Mismatches trigger 1 targeted correction pass before
            flagging the invoice for human review.
          </p>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-xl font-semibold text-ink">Production Security Controls</h2>
        <ul className="list-disc space-y-1.5 pl-5 text-sm text-muted">
          <li>Fail-fast startup guard rejects dev auth, demo extraction, or SQLite when <code>ENVIRONMENT=production</code>.</li>
          <li>Magic-byte file verification (PDF/PNG/JPEG) — never trusts client <code>Content-Type</code> headers.</li>
          <li>Formula-injection sanitization (<code>CWE-1236</code>) on every exported CSV, QuickBooks, Xero, and Excel cell.</li>
          <li>Atomic credit decrement with automatic refund on extraction failure to prevent overdrafts or unfair charges.</li>
          <li>SHA-256 hashed API keys for FastMCP & n8n; timing-safe HMAC webhook and admin secret comparisons.</li>
        </ul>
      </section>
    </article>
  );
}
