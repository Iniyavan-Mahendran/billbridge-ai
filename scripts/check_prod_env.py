"""Pre-deploy production environment validator.

Checks that required production env vars are present and insecure dev flags are OFF
without ever printing secret values.
"""

from __future__ import annotations

import os
import sys

REQUIRED_BACKEND = [
    "DATABASE_URL",
    "SUPABASE_JWT_SECRET",
    "ADMIN_METRICS_SECRET",
    "CORS_ORIGINS",
    "RAZORPAY_KEY_ID",
    "RAZORPAY_KEY_SECRET",
    "RAZORPAY_WEBHOOK_SECRET",
]

REQUIRED_FRONTEND = [
    "NEXT_PUBLIC_API_URL",
    "NEXT_PUBLIC_SUPABASE_URL",
    "NEXT_PUBLIC_SUPABASE_ANON_KEY",
]


def main() -> int:
    errors: list[str] = []
    warnings: list[str] = []

    if os.getenv("ENVIRONMENT", "") != "production":
        errors.append("ENVIRONMENT must be set to 'production'.")
    if os.getenv("ALLOW_DEMO_AUTH", "").lower() != "false":
        errors.append("ALLOW_DEMO_AUTH must be 'false'.")
    if os.getenv("ENABLE_DEMO_EXTRACTION", "").lower() != "false":
        errors.append("ENABLE_DEMO_EXTRACTION must be 'false'.")
    if os.getenv("NEXT_PUBLIC_ALLOW_DEMO_AUTH", "false").lower() != "false":
        errors.append("NEXT_PUBLIC_ALLOW_DEMO_AUTH must be 'false'.")

    db_url = os.getenv("DATABASE_URL", "")
    if db_url.startswith("sqlite"):
        errors.append("DATABASE_URL must point to PostgreSQL, not SQLite.")

    if not (os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")):
        errors.append("At least one LLM key (GEMINI_API_KEY or OPENAI_API_KEY) is required.")
    elif not os.getenv("OPENAI_API_KEY"):
        warnings.append("OPENAI_API_KEY not set — fallback router disabled.")

    for key in REQUIRED_BACKEND + REQUIRED_FRONTEND:
        if not os.getenv(key):
            errors.append(f"Missing required variable: {key}")

    if not os.getenv("SENTRY_DSN"):
        warnings.append("SENTRY_DSN not set — exception monitoring disabled.")

    for w in warnings:
        print(f"[WARN] {w}")
    if errors:
        for e in errors:
            print(f"[FAIL] {e}")
        print(f"\nProduction check FAILED with {len(errors)} issue(s).")
        return 1

    print("Production environment check PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
