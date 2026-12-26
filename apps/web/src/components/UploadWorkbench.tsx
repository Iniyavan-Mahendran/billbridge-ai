"use client";

import { useState, useRef } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  Loader2,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { extractInvoice, extractTrialInvoice, type Invoice } from "@/lib/api";

interface Props {
  authenticated?: boolean;
  onExtracted?: (inv: Invoice) => void;
}

function downloadClientCsv(inv: Invoice, kind: "csv" | "quickbooks" | "xero") {
  const esc = (v: unknown) => {
    const s = String(v ?? "");
    const safe = /^[=+\-@\t\r]/.test(s) ? `'${s}` : s;
    return `"${safe.replace(/"/g, '""')}"`;
  };
  let rows: (string | number)[][] = [];
  if (kind === "quickbooks") {
    rows = [
      ["*BillNo", "*Supplier", "*BillDate", "DueDate", "Currency", "*Category", "Description", "*Amount", "TaxAmount"],
      ...(inv.line_items.length
        ? inv.line_items.map((li) => [
            inv.invoice_number ?? "",
            inv.vendor_name_raw ?? "",
            inv.invoice_date ?? "",
            inv.due_date ?? "",
            inv.currency,
            "Accounts Payable",
            li.description,
            li.line_total,
            li.tax_amount,
          ])
        : [[
            inv.invoice_number ?? "",
            inv.vendor_name_raw ?? "",
            inv.invoice_date ?? "",
            inv.due_date ?? "",
            inv.currency,
            "Accounts Payable",
            "Invoice Total",
            inv.total_amount ?? "0",
            inv.tax_amount ?? "0",
          ]]),
    ];
  } else if (kind === "xero") {
    rows = [
      ["*ContactName", "*InvoiceNumber", "*InvoiceDate", "*DueDate", "Currency", "*Description", "*Quantity", "*UnitAmount", "*AccountCode"],
      ...(inv.line_items.length
        ? inv.line_items.map((li) => [
            inv.vendor_name_raw ?? "",
            inv.invoice_number ?? "",
            inv.invoice_date ?? "",
            inv.due_date ?? "",
            inv.currency,
            li.description,
            li.quantity,
            li.unit_price,
            "400",
          ])
        : [[
            inv.vendor_name_raw ?? "",
            inv.invoice_number ?? "",
            inv.invoice_date ?? "",
            inv.due_date ?? "",
            inv.currency,
            "Invoice Total",
            "1",
            inv.total_amount ?? "0",
            "400",
          ]]),
    ];
  } else {
    rows = [
      ["Invoice #", "Date", "Vendor", "Tax ID", "Currency", "Subtotal", "Tax", "Total", "Status", "Flags"],
      [
        inv.invoice_number ?? "",
        inv.invoice_date ?? "",
        inv.vendor_name_raw ?? "",
        inv.vendor_tax_id ?? "",
        inv.currency,
        inv.subtotal ?? "0",
        inv.tax_amount ?? "0",
        inv.total_amount ?? "0",
        inv.status,
        String(inv.validation_flags.length),
      ],
    ];
  }
  const csv = rows.map((r) => r.map(esc).join(",")).join("\n");
  const blob = new Blob([csv], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `billbridge_${kind}_${inv.invoice_number || "invoice"}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export function UploadWorkbench({ authenticated = false, onExtracted }: Props) {
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  async function processFile(file: File) {
    setError(null);
    setLoading(true);
    try {
      const result = authenticated
        ? await extractInvoice(file)
        : await extractTrialInvoice(file);
      setInvoice(result);
      onExtracted?.(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process file.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          const file = e.dataTransfer.files[0];
          if (file) void processFile(file);
        }}
        onClick={() => inputRef.current?.click()}
        className={`cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition ${
          dragging ? "border-accent bg-blue-50/60" : "border-border bg-surface hover:border-slate-400"
        }`}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
          className="hidden"
          onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) void processFile(file);
          }}
        />
        <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full border border-border bg-white text-accent">
          {loading ? <Loader2 className="h-5 w-5 animate-spin" /> : <Upload className="h-5 w-5" />}
        </div>
        <p className="text-base font-medium text-ink">
          {loading ? "Extracting & running math checks..." : "Drop a vendor invoice PDF, PNG, or JPG"}
        </p>
        <p className="mt-1 text-sm text-muted">
          Max 10 MB · Auto-checks line sums, taxes, dates & duplicates · Files purged after parse
        </p>
      </div>

      {error && (
        <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {invoice && (
        <div className="overflow-hidden rounded-xl border border-border bg-white shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-surface px-5 py-4">
            <div className="flex items-center gap-3">
              <FileText className="h-5 w-5 text-muted" />
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-ink">{invoice.vendor_name_raw || invoice.file_name}</span>
                  {invoice.status === "verified" ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
                      <AlertTriangle className="h-3.5 w-3.5" />
                      {invoice.status === "duplicate" ? "Duplicate" : "Needs Review"}
                    </span>
                  )}
                  {invoice.demo_mode && (
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600 ring-1 ring-slate-200">
                      Demo mode
                    </span>
                  )}
                </div>
                <p className="text-xs text-muted">
                  Invoice #{invoice.invoice_number || "N/A"} · {invoice.llm_model} · {invoice.latency_ms} ms · $
                  {Number(invoice.llm_cost_usd).toFixed(6)}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => downloadClientCsv(invoice, "quickbooks")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface"
              >
                <Download className="h-3.5 w-3.5" /> QuickBooks CSV
              </button>
              <button
                onClick={() => downloadClientCsv(invoice, "xero")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-medium text-ink hover:bg-surface"
              >
                <Download className="h-3.5 w-3.5" /> Xero CSV
              </button>
              <button
                onClick={() => downloadClientCsv(invoice, "csv")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-ink px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                <Download className="h-3.5 w-3.5" /> Summary CSV
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 border-b border-border px-5 py-4 text-sm sm:grid-cols-4">
            <div>
              <p className="text-xs text-muted">Invoice Date</p>
              <p className="mt-0.5 font-medium text-ink">{invoice.invoice_date || "—"}</p>
            </div>
            <div>
              <p className="text-xs text-muted">Tax ID</p>
              <p className="mt-0.5 font-mono text-xs font-medium text-ink">{invoice.vendor_tax_id || "—"}</p>
            </div>
            <div>
              <p className="text-xs text-muted">Subtotal / Tax</p>
              <p className="mt-0.5 font-medium text-ink">
                {invoice.currency} {invoice.subtotal} + {invoice.tax_amount}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted">Total Amount</p>
              <p className="mt-0.5 text-base font-semibold text-ink">
                {invoice.currency} {invoice.total_amount}
              </p>
            </div>
          </div>

          {invoice.validation_flags.length > 0 ? (
            <div className="space-y-2 border-b border-border bg-amber-50/40 px-5 py-4">
              <p className="text-xs font-semibold text-amber-900">Deterministic Validation Alerts</p>
              {invoice.validation_flags.map((flag, i) => (
                <div key={i} className="flex items-start gap-2 text-xs text-amber-900">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                  <span>
                    <strong className="font-mono">{flag.code}:</strong> {flag.message}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <div className="flex items-center gap-2 border-b border-border bg-emerald-50/40 px-5 py-3 text-xs text-emerald-800">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              All line-item sums, subtotal, tax math, and date checks passed.
            </div>
          )}

          {invoice.line_items.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-surface text-xs text-muted">
                  <tr>
                    <th className="px-5 py-2.5 font-medium">Description</th>
                    <th className="px-4 py-2.5 font-medium">Qty</th>
                    <th className="px-4 py-2.5 font-medium">Unit Price</th>
                    <th className="px-4 py-2.5 font-medium">Line Total</th>
                    <th className="px-5 py-2.5 font-medium">Conf.</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {invoice.line_items.map((li) => (
                    <tr key={li.id}>
                      <td className="px-5 py-3 font-medium text-ink">{li.description}</td>
                      <td className="px-4 py-3 font-mono text-xs text-muted">{li.quantity}</td>
                      <td className="px-4 py-3 font-mono text-xs text-muted">{li.unit_price}</td>
                      <td className="px-4 py-3 font-mono text-xs font-medium text-ink">{li.line_total}</td>
                      <td className="px-5 py-3 font-mono text-xs">
                        <span className={(li.confidence ?? 1) < 0.7 ? "text-amber-700 font-semibold" : "text-emerald-700"}>
                          {Math.round((li.confidence ?? 1) * 100)}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
