"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Copy, Download, KeyRound, LogOut, RefreshCw } from "lucide-react";
import { UploadWorkbench } from "@/components/UploadWorkbench";
import {
  ApiError,
  captureMagicLinkFromHash,
  exportInvoicesFile,
  fetchInvoices,
  fetchMe,
  rotateApiKey,
  signOut,
  startCheckout,
  type ExportFormat,
  type Invoice,
  type UserMe,
} from "@/lib/api";

export default function AppDashboardPage() {
  const [me, setMe] = useState<UserMe | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [newApiKey, setNewApiKey] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function refresh() {
    try {
      setError(null);
      const [u, invs] = await Promise.all([fetchMe(), fetchInvoices()]);
      setMe(u);
      setInvoices(invs);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setError("Please sign in to access your workspace.");
      } else {
        setError(err instanceof Error ? err.message : "Could not connect to API.");
      }
    }
  }

  useEffect(() => {
    captureMagicLinkFromHash();
    void refresh();
  }, []);

  async function handleExport(fmt: ExportFormat) {
    const ids = selected.length > 0 ? selected : invoices.map((i) => i.id);
    if (ids.length === 0) return;
    try {
      await exportInvoicesFile(ids, fmt);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    }
  }

  async function handleRotateKey() {
    const res = await rotateApiKey();
    setNewApiKey(res.api_key);
    await refresh();
  }

  async function handleCheckout(plan: "credit_pack_100" | "starter_monthly" | "pro_monthly") {
    try {
      const res = await startCheckout(plan, "USD");
      setNotice(
        `Checkout initialized via ${res.provider} (${res.order_id}, ${res.currency} ${(
          res.amount_minor / 100
        ).toFixed(2)})${res.demo_mode ? " — demo mode (add live Razorpay keys to collect real payments)" : ""}.`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Checkout failed.");
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-8 px-6 py-10">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-6">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">AP Verification Workspace</h1>
          <p className="mt-1 text-sm text-muted">
            {me ? `${me.email} · Plan: ${me.plan.toUpperCase()}` : "Loading account..."}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {me && (
            <div className="rounded-lg border border-border bg-surface px-4 py-2 text-sm">
              <span className="text-muted">Credits: </span>
              <span className="font-semibold text-ink">
                {me.credits_remaining} / {me.monthly_quota}
              </span>
            </div>
          )}
          <button
            onClick={() => void refresh()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-sm font-medium text-ink hover:bg-surface"
          >
            <RefreshCw className="h-4 w-4" /> Refresh
          </button>
          <button
            onClick={() => {
              signOut();
              window.location.href = "/login";
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-border px-3 py-2 text-sm font-medium text-muted hover:bg-surface hover:text-ink"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-lg border border-blue-200 bg-blue-50 px-4 py-3 text-sm text-blue-900">
          {notice}
        </div>
      )}

      <UploadWorkbench authenticated onExtracted={() => void refresh()} />

      <div className="overflow-hidden rounded-xl border border-border bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-surface px-5 py-3">
          <h2 className="text-sm font-semibold text-ink">Processed Invoices ({invoices.length})</h2>
          <div className="flex flex-wrap gap-2">
            {(["quickbooks_csv", "xero_csv", "xlsx", "csv"] as ExportFormat[]).map((fmt) => (
              <button
                key={fmt}
                onClick={() => void handleExport(fmt)}
                disabled={invoices.length === 0}
                className="inline-flex items-center gap-1 rounded-md border border-border bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-slate-50 disabled:opacity-40"
              >
                <Download className="h-3.5 w-3.5" />
                {fmt === "quickbooks_csv"
                  ? "QuickBooks"
                  : fmt === "xero_csv"
                  ? "Xero"
                  : fmt.toUpperCase()}
              </button>
            ))}
          </div>
        </div>

        {invoices.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-muted">
            No invoices processed yet. Drop a PDF above to populate your verified ledger.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border text-xs text-muted">
                <tr>
                  <th className="px-4 py-2.5">
                    <input
                      type="checkbox"
                      checked={selected.length === invoices.length}
                      onChange={(e) =>
                        setSelected(e.target.checked ? invoices.map((i) => i.id) : [])
                      }
                    />
                  </th>
                  <th className="px-4 py-2.5 font-medium">Vendor</th>
                  <th className="px-4 py-2.5 font-medium">Invoice #</th>
                  <th className="px-4 py-2.5 font-medium">Date</th>
                  <th className="px-4 py-2.5 font-medium">Total</th>
                  <th className="px-4 py-2.5 font-medium">Status</th>
                  <th className="px-4 py-2.5 font-medium">Flags</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {invoices.map((inv) => (
                  <tr key={inv.id} className="hover:bg-surface/60">
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={selected.includes(inv.id)}
                        onChange={(e) =>
                          setSelected((prev) =>
                            e.target.checked ? [...prev, inv.id] : prev.filter((id) => id !== inv.id)
                          )
                        }
                      />
                    </td>
                    <td className="px-4 py-3 font-medium text-ink">
                      <Link href={`/app/invoices/${inv.id}`} className="hover:text-accent hover:underline">
                        {inv.vendor_name_raw || inv.file_name}
                      </Link>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-muted">{inv.invoice_number || "—"}</td>
                    <td className="px-4 py-3 text-xs text-muted">{inv.invoice_date || "—"}</td>
                    <td className="px-4 py-3 font-mono text-xs font-medium text-ink">
                      {inv.currency} {inv.total_amount}
                    </td>
                    <td className="px-4 py-3">
                      {inv.status === "verified" ? (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-800">
                          <AlertTriangle className="h-3.5 w-3.5" /> {inv.status}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs text-muted">{inv.validation_flags.length}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
        <div className="rounded-xl border border-border bg-white p-5">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <KeyRound className="h-4 w-4 text-accent" /> API & MCP Access Key
          </div>
          <p className="mt-1 text-xs text-muted">
            Use this key in the FastMCP server (Claude/Cursor) or n8n email-ingest workflows.
          </p>
          <p className="mt-3 font-mono text-xs text-ink">
            Active prefix: {me?.api_key_prefix || "None generated yet"}
          </p>
          {newApiKey && (
            <div className="mt-3 flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 font-mono text-xs text-amber-950">
              <span className="truncate">{newApiKey}</span>
              <button
                onClick={() => void navigator.clipboard.writeText(newApiKey)}
                className="shrink-0 text-amber-800 hover:text-amber-950"
                title="Copy API key"
              >
                <Copy className="h-4 w-4" />
              </button>
            </div>
          )}
          <button
            onClick={() => void handleRotateKey()}
            className="mt-4 rounded-lg border border-border px-3 py-2 text-xs font-medium text-ink hover:bg-surface"
          >
            Generate / Rotate Key
          </button>
        </div>

        <div className="rounded-xl border border-border bg-white p-5">
          <h3 className="font-semibold text-ink">Upgrade Credits (Razorpay)</h3>
          <p className="mt-1 text-xs text-muted">
            Top up instantly or move to recurring automation capacity behind our pluggable BillingProvider.
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              onClick={() => void handleCheckout("credit_pack_100")}
              className="rounded-lg border border-border px-3 py-2 text-xs font-medium text-ink hover:bg-surface"
            >
              100 Credits — $9
            </button>
            <button
              onClick={() => void handleCheckout("starter_monthly")}
              className="rounded-lg bg-accent px-3 py-2 text-xs font-medium text-white hover:bg-accentDark"
            >
              Starter — $15/mo
            </button>
            <button
              onClick={() => void handleCheckout("pro_monthly")}
              className="rounded-lg bg-ink px-3 py-2 text-xs font-medium text-white hover:bg-slate-800"
            >
              Pro — $39/mo
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
