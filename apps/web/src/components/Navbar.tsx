import Link from "next/link";
import { FileCheck2 } from "lucide-react";

export function Navbar() {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight text-ink">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink text-white">
            <FileCheck2 className="h-4 w-4" />
          </span>
          <span>BillBridge AI</span>
        </Link>

        <nav className="flex items-center gap-6 text-sm font-medium text-muted">
          <Link href="/tools/pdf-invoice-to-quickbooks" className="hidden hover:text-ink sm:inline">
            QuickBooks Tool
          </Link>
          <Link href="/case-study" className="hover:text-ink">
            Architecture
          </Link>
          <Link href="/#pricing" className="hidden hover:text-ink sm:inline">
            Pricing
          </Link>
          <Link href="/login" className="hidden hover:text-ink sm:inline">
            Sign in
          </Link>
          <Link
            href="/app"
            className="rounded-lg bg-ink px-4 py-2 text-white transition hover:bg-slate-800"
          >
            Open App
          </Link>
        </nav>
      </div>
    </header>
  );
}
