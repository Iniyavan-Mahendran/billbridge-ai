import type { Metadata } from "next";
import "./globals.css";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "BillBridge AI — Verified Invoice PDF to QuickBooks, Xero & Excel",
  description:
    "Extract vendor PDF invoices with deterministic math verification, duplicate detection, and one-click QuickBooks, Xero, Excel, and MCP exports.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-white text-ink antialiased">
        <Navbar />
        <main>{children}</main>
        <footer className="border-t border-border bg-surface">
          <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-4 px-6 py-8 text-sm text-muted md:flex-row md:items-center">
            <p>© 2026 BillBridge AI. Raw invoice files are processed in memory and not retained on disk.</p>
            <div className="flex flex-wrap gap-6">
              <a href="/tools/pdf-invoice-to-quickbooks" className="hover:text-ink">
                PDF to QuickBooks
              </a>
              <a href="/case-study" className="hover:text-ink">
                Architecture & Evals
              </a>
              <a href="/app" className="hover:text-ink">
                Dashboard
              </a>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
