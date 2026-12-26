import type { Metadata } from "next";
import { UploadWorkbench } from "@/components/UploadWorkbench";

export const metadata: Metadata = {
  title: "Free PDF Invoice to QuickBooks CSV Converter — BillBridge AI",
  description:
    "Convert vendor PDF invoices into QuickBooks Online bill-import CSV files with automatic line-item math checks and duplicate detection.",
};

export default function PdfToQuickBooksPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-10 px-6 py-14">
      <div className="text-center">
        <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-4xl">
          PDF Invoice to QuickBooks CSV Converter
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-base text-muted">
          Upload a vendor bill PDF, verify line items automatically, and download a clean QuickBooks Online
          bill-import CSV — no signup required for your first scans.
        </p>
      </div>

      <UploadWorkbench />

      <div className="grid grid-cols-1 gap-6 rounded-xl border border-border bg-surface p-6 text-sm text-muted md:grid-cols-2">
        <div>
          <h2 className="font-semibold text-ink">Mapped QuickBooks Columns</h2>
          <p className="mt-1">
            Exports <code>*BillNo</code>, <code>*Supplier</code>, <code>*BillDate</code>, <code>DueDate</code>,{" "}
            <code>Currency</code>, <code>*Category</code>, <code>Description</code>, <code>*Amount</code>, and{" "}
            <code>TaxAmount</code> ready for review and import.
          </p>
        </div>
        <div>
          <h2 className="font-semibold text-ink">Formula-Safe & Private</h2>
          <p className="mt-1">
            Dangerous leading characters (<code>=</code>, <code>+</code>, <code>-</code>, <code>@</code>) are
            neutralized against spreadsheet injection, and raw PDF bytes are never saved to disk.
          </p>
        </div>
      </div>
    </div>
  );
}
