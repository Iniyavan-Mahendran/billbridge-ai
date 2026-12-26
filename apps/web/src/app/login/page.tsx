"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Lock, Mail, Sparkles } from "lucide-react";
import {
  ALLOW_DEMO_AUTH,
  IS_SUPABASE_CONFIGURED,
  sendMagicLink,
  setSession,
  signInWithPassword,
  signUpWithPassword,
} from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"signin" | "signup" | "magic">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setLoading(true);
    try {
      if (mode === "magic") {
        await sendMagicLink(email);
        setMessage("Check your inbox for a one-click sign-in link.");
      } else if (mode === "signup") {
        const { needsConfirm } = await signUpWithPassword(email, password);
        if (needsConfirm) {
          setMessage("Account created. Check your email to confirm before signing in.");
        } else {
          router.push("/app");
        }
      } else {
        await signInWithPassword(email, password);
        router.push("/app");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  function continueDemo() {
    const clean = email.trim().toLowerCase() || "demo@billbridge.local";
    setSession(`demo:${clean}`, clean);
    router.push("/app");
  }

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-md flex-col justify-center px-6 py-12">
      <div className="rounded-2xl border border-border bg-white p-8 shadow-sm">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">
          {mode === "signup" ? "Create your workspace" : "Sign in to BillBridge AI"}
        </h1>
        <p className="mt-1.5 text-sm text-muted">
          Access your verified invoice ledger, exports, MCP API keys, and credits.
        </p>

        {!IS_SUPABASE_CONFIGURED && (
          <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
            Production Supabase Auth keys are not configured in this environment yet.
          </div>
        )}

        <form onSubmit={(e) => void handleSubmit(e)} className="mt-6 space-y-4">
          <div>
            <label className="block text-xs font-medium text-ink">Work email</label>
            <div className="relative mt-1">
              <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@agency.com"
                className="w-full rounded-lg border border-border py-2 pl-9 pr-3 text-sm outline-none focus:border-accent"
              />
            </div>
          </div>

          {mode !== "magic" && (
            <div>
              <label className="block text-xs font-medium text-ink">Password</label>
              <div className="relative mt-1">
                <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-muted" />
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-lg border border-border py-2 pl-9 pr-3 text-sm outline-none focus:border-accent"
                />
              </div>
            </div>
          )}

          {error && (
            <p className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-800">{error}</p>
          )}
          {message && (
            <p className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              {message}
            </p>
          )}

          <button
            type="submit"
            disabled={loading || !IS_SUPABASE_CONFIGURED}
            className="w-full rounded-lg bg-ink py-2.5 text-sm font-medium text-white transition hover:bg-slate-800 disabled:opacity-45"
          >
            {loading
              ? "Working..."
              : mode === "magic"
              ? "Send magic link"
              : mode === "signup"
              ? "Create account"
              : "Sign in"}
          </button>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
          <button
            type="button"
            onClick={() => setMode(mode === "signup" ? "signin" : "signup")}
            className="hover:text-ink"
          >
            {mode === "signup" ? "Already have an account? Sign in" : "Need an account? Sign up"}
          </button>
          <button
            type="button"
            onClick={() => setMode(mode === "magic" ? "signin" : "magic")}
            className="hover:text-ink"
          >
            {mode === "magic" ? "Use password" : "Use magic link"}
          </button>
        </div>

        {ALLOW_DEMO_AUTH && (
          <div className="mt-6 border-t border-border pt-5">
            <button
              type="button"
              onClick={continueDemo}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-border bg-surface py-2 text-xs font-medium text-ink hover:bg-slate-100"
            >
              <Sparkles className="h-3.5 w-3.5 text-accent" />
              Continue in Local Demo Mode
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
