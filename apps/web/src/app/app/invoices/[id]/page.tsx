"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Plus,
  Save,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import {
  deleteInvoice,
  exportInvoicesFile,
  fetchInvoice,
  updateInvoice,
  type ExportFormat,
  type Invoice,
} from "@/lib/api";

interface EditableLine {
  description: string;
  sku_or_code: string;
  quantity: string;
  unit_price: string;
  tax_rate: string;
  tax_amount: string;
  line_total: string;
}

export default function InvoiceReviewPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;

  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [vendor, setVendor] = useState("");
  const [taxId, setTaxId] = useState("");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [invoiceDate, setInvoiceDate] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [taxRegion, setTaxRegion] = useState<"global" | "us" | "eu" | "uk" | "in_gst">("global");
  const [subtotal, setSubtotal] = useState("0");
  const [taxAmount, setTaxAmount] = useState("0");
  const [discountAmount, setDiscountAmount] = useState("0");
  const [totalAmount, setTotalAmount] = useState("0");
  const [lines, setLines] = useState<EditableLine[]>([]);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function hydrate(inv: Invoice) {
    setInvoice(inv);
    setVendor(inv.vendor_name_raw || "");
    setTaxId(inv.vendor_tax_id || "");
    setInvoiceNumber(inv.invoice_number || "");
    setInvoiceDate(inv.invoice_date || "");
    setDueDate(inv.due_date || "");
    setCurrency(inv.currency || "USD");
    setTaxRegion((inv.tax_region as "global" | "us" | "eu" | "uk" | "in_gst") || "global");
    setSubtotal(String(inv.subtotal ?? "0"));
    setTaxAmount(String(inv.tax_amount ?? "0"));
    setDiscountAmount(String(inv.discount_amount ?? "0"));
    setTotalAmount(String(inv.total_amount ?? "0"));
    setLines(
      (inv.line_items || []).map((li) => ({
        description: li.description,
        sku_or_code: li.sku_or_code || "",
        quantity: String(li.quantity),
        unit_price: String(li.unit_price),
        tax_rate: String(li.tax_rate),
        tax_amount: String(li.tax_amount),
        line_total: String(li.line_total),
      }))
    );
  }

  useEffect(() => {
    if (!id) return;
    fetchInvoice(id)
      .then(hydrate)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load invoice."));
  }, [id]);

  async function handleSave() {
    if (!id) return;
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateInvoice(id, {
        vendor_name_raw: vendor,
        vendor_tax_id: taxId || null,
        invoice_number: invoiceNumber || null,
        invoice_date: invoiceDate || null,
        due_date: dueDate || null,
        currency: currency.toUpperCase().slice(0, 3),
        tax_region: taxRegion,
        subtotal: Number(subtotal) || 0,
        tax_amount: Number(taxAmount) || 0,
        discount_amount: Number(discountAmount) || 0,
        total_amount: Number(totalAmount) || 0,
        line_items: lines.map((l) => ({
          description: l.description || "Item",
          sku_or_code: l.sku_or_code || null,
          quantity: Number(l.quantity) || 0,
          unit_price: Number(l.unit_price) || 0,
          tax_rate: Number(l.tax_rate) || 0,
          tax_amount: Number(l.tax_amount) || 0,
          line_total: Number(l.line_total) || 0,
        })),
      });
      hydrate(updated);
      setMessage("Saved and re-verified with deterministic math & tax checks.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!id || !confirm("Delete this invoice record permanently?")) return;
    await deleteInvoice(id);
    router.push("/app");
  }

  function updateLine(idx: number, key: keyof EditableLine, value: string) {
    setLines((prev) => prev.map((row, i) => (i === idx ? { ...row, [key]: value } : row)));
  }

  if (!invoice && !error) {
    return <div className="mx-auto max-w-5xl px-6 py-16 text-sm text-muted">Loading invoice...</div>;
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6 px-6 py-10">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-border pb-5">
        <div>
          <Link href="/app" className="inline-flex items-center gap-1.5 text-xs font-medium text-muted hover:text-ink">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to workspace
          </Link>
          <div className="mt-2 flex items-center gap-3">
            <h1 className="text-2xl font-semibold tracking-tight text-ink">
              {invoice?.vendor_name_raw || invoice?.file_name || "Invoice Review"}
            </h1>
            {invoice?.status === "verified" ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-3.5 w-3.5" /> Verified
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-200">
                <AlertTriangle className="h-3.5 w-3.5" /> {invoice?.status}
              </span>
            )}
          </div>
          {invoice && (
            <p className="mt-1 text-xs text-muted">
              Model: {invoice.llm_model} · {invoice.latency_ms} ms · ${Number(invoice.llm_cost_usd).toFixed(6)}
              {invoice.demo_mode ? " · Demo mode" : ""}
            </p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {invoice &&
            (["quickbooks_csv", "xero_csv", "xlsx"] as ExportFormat[]).map((fmt) => (
              <button
                key={fmt}
                onClick={() => void exportInvoicesFile([invoice.id], fmt)}
                className="inline-flex items-center gap-1 rounded-lg border border-border px-3 py-2 text-xs font-medium text-ink hover:bg-surface"
              >
                <Download className="h-3.5 w-3.5" />
                {fmt === "quickbooks_csv" ? "QuickBooks" : fmt === "xero_csv" ? "Xero" : "Excel"}
              </button>
            ))}
          <button
            onClick={() => void handleSave()}
            disabled={saving}
            className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-4 py-2 text-xs font-medium text-white hover:bg-accentDark disabled:opacity-50"
          >
            <Save className="h-3.5 w-3.5" /> {saving ? "Saving..." : "Save & Re-Verify"}
          </button>
          <button
            onClick={() => void handleDelete()}
            className="inline-flex items-center gap-1 rounded-lg border border-red-200 px-3 py-2 text-xs font-medium text-red-700 hover:bg-red-50"
            title="Delete invoice"
          >
            <Trash2 className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">{error}</div>
      )}
      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {message}
        </div>
      )}

      {invoice && invoice.validation_flags.length > 0 ? (
        <div className="space-y-1.5 rounded-xl border border-amber-200 bg-amber-50/50 p-4 text-xs text-amber-950">
          <p className="font-semibold">Validation Flags Requiring Attention ({invoice.validation_flags.length})</p>
          {invoice.validation_flags.map((f, i) => (
            <div key={i} className="flex items-start gap-2">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>
                <strong className="font-mono">{f.code}:</strong> {f.message}
              </span>
            </div>
          ))}
        </div>
      ) : (
        invoice && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50/50 p-4 text-xs text-emerald-800">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            All deterministic math, tax-ID, and date checks pass. Ready for accounting import.
          </div>
        )
      )}

      {/* Header Fields */}
      <section className="grid grid-cols-1 gap-4 rounded-xl border border-border bg-white p-5 sm:grid-cols-2 lg:grid-cols-4">
        <label className="block text-xs">
          <span className="font-medium text-muted">Vendor Name</span>
          <input value={vendor} onChange={(e) => setVendor(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Invoice Number</span>
          <input value={invoiceNumber} onChange={(e) => setInvoiceNumber(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Tax ID (EIN / VAT / GSTIN)</span>
          <input value={taxId} onChange={(e) => setTaxId(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Tax Region</span>
          <select
            value={taxRegion}
            onChange={(e) => setTaxRegion(e.target.value as typeof taxRegion)}
            className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 text-sm"
          >
            <option value="global">Global</option>
            <option value="us">US (EIN)</option>
            <option value="eu">EU (VAT)</option>
            <option value="uk">UK (VAT)</option>
            <option value="in_gst">India (GSTIN)</option>
          </select>
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Invoice Date</span>
          <input type="date" value={invoiceDate} onChange={(e) => setInvoiceDate(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Due Date</span>
          <input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Currency (ISO)</span>
          <input value={currency} onChange={(e) => setCurrency(e.target.value)} maxLength={3} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm uppercase" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Subtotal</span>
          <input type="number" step="0.01" value={subtotal} onChange={(e) => setSubtotal(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Tax Amount</span>
          <input type="number" step="0.01" value={taxAmount} onChange={(e) => setTaxAmount(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Discount</span>
          <input type="number" step="0.01" value={discountAmount} onChange={(e) => setDiscountAmount(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm" />
        </label>
        <label className="block text-xs">
          <span className="font-medium text-muted">Grand Total</span>
          <input type="number" step="0.01" value={totalAmount} onChange={(e) => setTotalAmount(e.target.value)} className="mt-1 w-full rounded-md border border-border px-2.5 py-1.5 font-mono text-sm font-semibold" />
        </label>
      </section>

      {/* Editable Line Items */}
      <section className="overflow-hidden rounded-xl border border-border bg-white">
        <div className="flex items-center justify-between border-b border-border bg-surface px-5 py-3">
          <h2 className="text-sm font-semibold text-ink">Line Items ({lines.length})</h2>
          <button
            type="button"
            onClick={() =>
              setLines((prev) => [
                ...prev,
                { description: "", sku_or_code: "", quantity: "1", unit_price: "0", tax_rate: "0", tax_amount: "0", line_total: "0" },
              ])
            }
            className="inline-flex items-center gap-1 rounded-md border border-border bg-white px-2.5 py-1 text-xs font-medium text-ink hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" /> Add row
          </button>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border text-muted">
              <tr>
                <th className="px-4 py-2 font-medium">Description</th>
                <th className="px-3 py-2 font-medium">Qty</th>
                <th className="px-3 py-2 font-medium">Unit Price</th>
                <th className="px-3 py-2 font-medium">Line Total</th>
                <th className="px-3 py-2" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {lines.map((row, idx) => (
                <tr key={idx}>
                  <td className="px-4 py-2">
                    <input value={row.description} onChange={(e) => updateLine(idx, "description", e.target.value)} className="w-full min-w-[200px] rounded border border-border px-2 py-1" />
                  </td>
                  <td className="px-3 py-2">
                    <input type="number" step="0.001" value={row.quantity} onChange={(e) => updateLine(idx, "quantity", e.target.value)} className="w-20 rounded border border-border px-2 py-1 font-mono" />
                  </td>
                  <td className="px-3 py-2">
                    <input type="number" step="0.01" value={row.unit_price} onChange={(e) => updateLine(idx, "unit_price", e.target.value)} className="w-24 rounded border border-border px-2 py-1 font-mono" />
                  </td>
                  <td className="px-3 py-2">
                    <input type="number" step="0.01" value={row.line_total} onChange={(e) => updateLine(idx, "line_total", e.target.value)} className="w-24 rounded border border-border px-2 py-1 font-mono font-medium" />
                  </td>
                  <td className="px-3 py-2 text-right">
                    <button
                      type="button"
                      onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-muted hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
