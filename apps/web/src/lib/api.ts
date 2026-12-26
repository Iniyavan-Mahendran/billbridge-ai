export interface ValidationFlag {
  code: string;
  severity: "info" | "warning" | "error";
  field: string;
  message: string;
}

export interface LineItem {
  id?: string;
  line_order?: number;
  description: string;
  sku_or_code: string | null;
  quantity: string | number;
  unit_price: string | number;
  tax_rate: string | number;
  tax_amount: string | number;
  line_total: string | number;
  confidence?: number;
}

export interface Invoice {
  id: string;
  file_name: string;
  status: "processing" | "verified" | "needs_review" | "duplicate" | "failed";
  invoice_number: string | null;
  invoice_date: string | null;
  due_date: string | null;
  currency: string;
  vendor_name_raw: string | null;
  vendor_tax_id: string | null;
  tax_region: string;
  subtotal: string | null;
  tax_amount: string | null;
  discount_amount: string;
  total_amount: string | null;
  validation_flags: ValidationFlag[];
  confidence_score: number | null;
  is_duplicate: boolean;
  demo_mode: boolean;
  llm_model: string | null;
  llm_tokens_in: number;
  llm_tokens_out: number;
  llm_cost_usd: string;
  latency_ms: number;
  created_at: string;
  line_items: LineItem[];
}

export interface InvoiceUpdatePayload {
  vendor_name_raw?: string | null;
  vendor_tax_id?: string | null;
  invoice_number?: string | null;
  invoice_date?: string | null;
  due_date?: string | null;
  currency?: string;
  tax_region?: "global" | "us" | "eu" | "uk" | "in_gst";
  subtotal?: number;
  tax_amount?: number;
  discount_amount?: number;
  total_amount?: number;
  line_items?: {
    description: string;
    sku_or_code: string | null;
    quantity: number;
    unit_price: number;
    tax_rate: number;
    tax_amount: number;
    line_total: number;
  }[];
}

export interface UserMe {
  id: string;
  email: string;
  plan: string;
  credits_remaining: number;
  monthly_quota: number;
  api_key_prefix: string | null;
  created_at: string;
}

export type ExportFormat = "csv" | "xlsx" | "json" | "quickbooks_csv" | "xero_csv";

const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const SUPABASE_URL = (process.env.NEXT_PUBLIC_SUPABASE_URL || "").replace(/\/$/, "");
const SUPABASE_ANON_KEY = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY || "";

export const IS_SUPABASE_CONFIGURED = Boolean(SUPABASE_URL && SUPABASE_ANON_KEY);
export const ALLOW_DEMO_AUTH = process.env.NEXT_PUBLIC_ALLOW_DEMO_AUTH !== "false";

function authHeaders(): HeadersInit {
  const token = typeof window !== "undefined" ? window.localStorage.getItem("bb_token") : null;
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export function setSession(token: string, email: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem("bb_token", token);
  window.localStorage.setItem("bb_email", email);
}

export function getStoredToken(): string | null {
  return typeof window !== "undefined" ? window.localStorage.getItem("bb_token") : null;
}

export function getStoredEmail(): string | null {
  return typeof window !== "undefined" ? window.localStorage.getItem("bb_email") : null;
}

export function signOut(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem("bb_token");
  window.localStorage.removeItem("bb_email");
}

export function captureMagicLinkFromHash(): boolean {
  if (typeof window === "undefined" || !window.location.hash.includes("access_token=")) {
    return false;
  }
  const params = new URLSearchParams(window.location.hash.slice(1));
  const token = params.get("access_token");
  if (!token) return false;
  setSession(token, params.get("email") || "supabase-user");
  window.history.replaceState(null, "", window.location.pathname + window.location.search);
  return true;
}

async function supabaseAuthRequest(path: string, body: Record<string, unknown>) {
  if (!IS_SUPABASE_CONFIGURED) {
    throw new Error("Supabase Auth is not configured. Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.");
  }
  const res = await fetch(`${SUPABASE_URL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      apikey: SUPABASE_ANON_KEY,
    },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error_description || data.msg || data.message || `Auth error ${res.status}`);
  }
  return data;
}

export async function signInWithPassword(email: string, password: string): Promise<void> {
  const data = await supabaseAuthRequest("/auth/v1/token?grant_type=password", { email, password });
  setSession(data.access_token, data.user?.email || email);
}

export async function signUpWithPassword(email: string, password: string): Promise<{ needsConfirm: boolean }> {
  const data = await supabaseAuthRequest("/auth/v1/signup", { email, password });
  if (data.access_token) {
    setSession(data.access_token, data.user?.email || email);
    return { needsConfirm: false };
  }
  return { needsConfirm: true };
}

export async function sendMagicLink(email: string): Promise<void> {
  const redirectTo = typeof window !== "undefined" ? `${window.location.origin}/app` : undefined;
  await supabaseAuthRequest("/auth/v1/otp", { email, create_user: true, options: { emailRedirectTo: redirectTo } });
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function parseError(res: Response, fallback: string): Promise<ApiError> {
  const body = await res.json().catch(() => ({ detail: fallback }));
  return new ApiError(body.detail || `${fallback} (${res.status})`, res.status);
}

export async function extractTrialInvoice(file: File): Promise<Invoice> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/v1/extract/trial`, { method: "POST", body: form });
  if (!res.ok) throw await parseError(res, "Upload failed.");
  return res.json();
}

export async function extractInvoice(file: File): Promise<Invoice> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/v1/invoices/extract`, {
    method: "POST",
    headers: authHeaders(),
    body: form,
  });
  if (!res.ok) throw await parseError(res, "Upload failed.");
  return res.json();
}

export async function fetchMe(): Promise<UserMe> {
  const res = await fetch(`${API_BASE}/api/v1/me`, { headers: authHeaders() });
  if (!res.ok) throw await parseError(res, "Unable to load account.");
  return res.json();
}

export async function fetchInvoices(status?: string): Promise<Invoice[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  const res = await fetch(`${API_BASE}/api/v1/invoices${qs}`, { headers: authHeaders() });
  if (!res.ok) throw await parseError(res, "Unable to load invoices.");
  return res.json();
}

export async function fetchInvoice(id: string): Promise<Invoice> {
  const res = await fetch(`${API_BASE}/api/v1/invoices/${encodeURIComponent(id)}`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw await parseError(res, "Invoice not found.");
  return res.json();
}

export async function updateInvoice(id: string, payload: InvoiceUpdatePayload): Promise<Invoice> {
  const res = await fetch(`${API_BASE}/api/v1/invoices/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw await parseError(res, "Failed to update invoice.");
  return res.json();
}

export async function deleteInvoice(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/invoices/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) throw await parseError(res, "Failed to delete invoice.");
}

export async function exportInvoicesFile(invoiceIds: string[], format: ExportFormat): Promise<void> {
  const res = await fetch(`${API_BASE}/api/v1/invoices/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ invoice_ids: invoiceIds, format }),
  });
  if (!res.ok) throw await parseError(res, "Export failed.");
  const blob = await res.blob();
  const disp = res.headers.get("content-disposition") || "";
  const match = disp.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : `billbridge.${format}`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export async function rotateApiKey(): Promise<{ api_key: string; prefix: string }> {
  const res = await fetch(`${API_BASE}/api/v1/api-keys/rotate`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!res.ok) throw await parseError(res, "Failed to rotate API key.");
  return res.json();
}

export async function startCheckout(
  plan: "credit_pack_100" | "starter_monthly" | "pro_monthly",
  currency: "USD" | "INR"
) {
  const res = await fetch(`${API_BASE}/api/v1/billing/checkout`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ plan, currency }),
  });
  if (!res.ok) throw await parseError(res, "Checkout initialization failed.");
  return res.json();
}
