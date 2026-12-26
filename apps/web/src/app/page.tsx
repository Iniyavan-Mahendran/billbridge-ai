import { Check, Cpu, FileSpreadsheet, ShieldCheck, Webhook } from "lucide-react";
import Link from "next/link";
import { UploadWorkbench } from "@/components/UploadWorkbench";

const PLANS = [
  {
    name: "Free Trial",
    price: "$0",
    cadence: "forever",
    desc: "Test messy vendor PDFs immediately with zero card required.",
    features: [
      "10 verified invoices / month",
      "Line-item math & tax validation",
      "QuickBooks, Xero & CSV exports",
      "Instant zero-retention processing",
    ],
    cta: "Start Free",
    href: "/app",
    featured: false,
  },
  {
    name: "Starter",
    price: "$15",
    cadence: "/month",
    desc: "Built for freelancers, studios, and growing SMB ops teams.",
    features: [
      "150 verified invoices / month",
      "Duplicate invoice detection",
      "Multi-sheet Excel (.xlsx) export",
      "Email & Slack mismatch alerts",
    ],
    cta: "Choose Starter",
    href: "/app?plan=starter_monthly",
    featured: true,
  },
  {
    name: "Pro / Agency",
    price: "$39",
    cadence: "/month",
    desc: "For bookkeepers, agencies, and automated AP pipelines.",
    features: [
      "600 verified invoices / month",
      "REST API & n8n webhook kit",
      "Read-only FastMCP server",
      "Priority LLM fallback routing",
    ],
    cta: "Choose Pro",
    href: "/app?plan=pro_monthly",
    featured: false,
  },
];

export default function HomePage() {
  return (
    <div>
      {/* Hero + Live Zero-Login Utility */}
      <section className="mx-auto max-w-5xl px-6 pb-20 pt-16">
        <div className="mx-auto max-w-2xl text-center">
          <h1 className="text-4xl font-semibold tracking-tight text-ink sm:text-5xl">
            Stop typing vendor invoices—and stop trusting raw AI OCR.
          </h1>
          <p className="mt-4 text-lg leading-relaxed text-muted">
            Upload PDF invoices, verify every line total and tax calculation deterministically, catch
            duplicates, and export clean QuickBooks, Xero, or Excel files in seconds.
          </p>
        </div>

        <div className="mx-auto mt-10 max-w-3xl">
          <UploadWorkbench />
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 border-t border-border pt-10 sm:grid-cols-4">
          <div className="space-y-1.5">
            <ShieldCheck className="h-5 w-5 text-accent" />
            <h3 className="text-sm font-semibold text-ink">Deterministic math checks</h3>
            <p className="text-xs leading-relaxed text-muted">
              Every subtotal, tax, date, and line sum is verified in code before export.
            </p>
          </div>
          <div className="space-y-1.5">
            <FileSpreadsheet className="h-5 w-5 text-accent" />
            <h3 className="text-sm font-semibold text-ink">Accounting-ready exports</h3>
            <p className="text-xs leading-relaxed text-muted">
              QuickBooks CSV, Xero CSV, Excel (.xlsx), and formula-safe CSV in one click.
            </p>
          </div>
          <div className="space-y-1.5">
            <Webhook className="h-5 w-5 text-accent" />
            <h3 className="text-sm font-semibold text-ink">n8n & API automation</h3>
            <p className="text-xs leading-relaxed text-muted">
              Pipe inbox PDFs straight into Sheets, Slack alerts, or your ERP webhook.
            </p>
          </div>
          <div className="space-y-1.5">
            <Cpu className="h-5 w-5 text-accent" />
            <h3 className="text-sm font-semibold text-ink">MCP-native queries</h3>
            <p className="text-xs leading-relaxed text-muted">
              Connect Claude or Cursor securely to inspect spend and flagged discrepancies.
            </p>
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section id="pricing" className="border-t border-border bg-surface py-20">
        <div className="mx-auto max-w-5xl px-6">
          <div className="max-w-xl">
            <h2 className="text-3xl font-semibold tracking-tight text-ink">Simple, transparent pricing</h2>
            <p className="mt-2 text-muted">
              Start free. Need a one-time batch? Grab 100 invoice credits for <strong>$9</strong> inside the app.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            {PLANS.map((plan) => (
              <div
                key={plan.name}
                className={`flex flex-col rounded-xl border bg-white p-6 ${
                  plan.featured ? "border-accent ring-1 ring-accent" : "border-border"
                }`}
              >
                <h3 className="text-base font-semibold text-ink">{plan.name}</h3>
                <div className="mt-3 flex items-baseline gap-1">
                  <span className="text-3xl font-semibold tracking-tight text-ink">{plan.price}</span>
                  <span className="text-sm text-muted">{plan.cadence}</span>
                </div>
                <p className="mt-2 text-sm text-muted">{plan.desc}</p>
                <ul className="mt-6 flex-1 space-y-2.5 text-sm text-ink">
                  {plan.features.map((feat) => (
                    <li key={feat} className="flex items-start gap-2">
                      <Check className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
                      <span>{feat}</span>
                    </li>
                  ))}
                </ul>
                <Link
                  href={plan.href}
                  className={`mt-6 rounded-lg px-4 py-2.5 text-center text-sm font-medium transition ${
                    plan.featured
                      ? "bg-accent text-white hover:bg-accentDark"
                      : "border border-border text-ink hover:bg-surface"
                  }`}
                >
                  {plan.cta}
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
