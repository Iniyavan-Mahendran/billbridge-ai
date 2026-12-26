# ADR-002: Razorpay Behind Pluggable `BillingProvider` vs. Merchant of Record

- **Status:** Accepted (with flagged review gate before scaling EU/US USD volume)
- **Decision:** Implement **Razorpay** first behind a clean `BillingProvider` abstract base class (`apps/api/app/services/billing.py`), paired with HMAC-SHA256 verification and idempotent event storage.
- **Context & Risk:** Razorpay is a **Payment Gateway (PG)**, **not** a Merchant of Record (MoR). For a **Global English SMB/Agency-first** launch, international cards require separate Razorpay activation, and cross-border VAT/sales-tax obligations + RBI Purpose Code/FIRA/FIRC documentation remain the founder's responsibility.
- **Mitigation:** `MorStubProvider` preserves a clean swap seam to adopt **Dodo Payments** or **Paddle** (MoR) with zero frontend or webhook-table schema rewrites once global recurring USD volume justifies migration. Note: Lemon Squeezy is intentionally excluded (shutting down March 31, 2027).
