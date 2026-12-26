"""Pluggable BillingProvider interface — Razorpay implemented first.

ADR-002 Note:
Razorpay is a Payment Gateway (PG), NOT a Merchant of Record (MoR). When selling
directly to US/EU/UK SMBs, international tax/VAT & RBI export compliance stay with
the merchant. Keeping billing behind this ABC lets us swap in an MoR (e.g., Dodo
Payments or Paddle) cleanly without rewriting API routes or UI checkout logic.
"""

from __future__ import annotations

import secrets
from abc import ABC, abstractmethod

import httpx

from app.config import Settings
from app.schemas import CheckoutResponse
from app.security import verify_hmac_sha256

# Canonical plan catalog (minor currency units: cents for USD, paise for INR).
PLAN_CATALOG: dict[str, dict] = {
    "credit_pack_100": {"credits": 100, "plan": "free", "USD": 900, "INR": 49900, "monthly_quota": None},
    "starter_monthly": {"credits": 150, "plan": "starter", "USD": 1500, "INR": 69900, "monthly_quota": 150},
    "pro_monthly": {"credits": 600, "plan": "pro", "USD": 3900, "INR": 199900, "monthly_quota": 600},
}

RAZORPAY_COMPLIANCE_NOTE = (
    "Razorpay acts as a Payment Gateway (not a Merchant of Record). Verify international card "
    "enablement and cross-border VAT/sales-tax obligations before scaling EU/US USD billing."
)


class BillingProvider(ABC):
    name: str

    @abstractmethod
    async def create_checkout(
        self, *, user_id: str, email: str, plan: str, currency: str
    ) -> CheckoutResponse:
        raise NotImplementedError

    @abstractmethod
    def verify_webhook(self, body: bytes, signature: str) -> bool:
        raise NotImplementedError


class RazorpayProvider(BillingProvider):
    name = "razorpay"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def create_checkout(
        self, *, user_id: str, email: str, plan: str, currency: str
    ) -> CheckoutResponse:
        spec = PLAN_CATALOG[plan]
        amount_minor = int(spec[currency])

        if not (self.settings.razorpay_key_id and self.settings.razorpay_key_secret):
            # Clean sandbox response for local/demo mode before live keys are added.
            return CheckoutResponse(
                provider=self.name,
                order_id=f"order_demo_{secrets.token_hex(6)}",
                amount_minor=amount_minor,
                currency=currency,
                plan=plan,
                key_id="rzp_test_placeholder",
                demo_mode=True,
                compliance_note=RAZORPAY_COMPLIANCE_NOTE,
            )

        payload = {
            "amount": amount_minor,
            "currency": currency,
            "receipt": f"bb_{user_id[:8]}_{secrets.token_hex(4)}",
            "notes": {"user_id": user_id, "email": email, "plan": plan},
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(
                "https://api.razorpay.com/v1/orders",
                auth=(self.settings.razorpay_key_id, self.settings.razorpay_key_secret),
                json=payload,
            )
            resp.raise_for_status()
            order = resp.json()

        return CheckoutResponse(
            provider=self.name,
            order_id=order["id"],
            amount_minor=amount_minor,
            currency=currency,
            plan=plan,
            key_id=self.settings.razorpay_key_id,
            demo_mode=False,
            compliance_note=RAZORPAY_COMPLIANCE_NOTE,
        )

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        return verify_hmac_sha256(body, signature, self.settings.razorpay_webhook_secret)


class MorStubProvider(BillingProvider):
    """Future plug-in seam for Dodo Payments / Paddle Merchant of Record."""

    name = "mor_stub"

    async def create_checkout(
        self, *, user_id: str, email: str, plan: str, currency: str
    ) -> CheckoutResponse:
        raise NotImplementedError(
            "Configure Dodo Payments or Paddle credentials to activate MoR checkout."
        )

    def verify_webhook(self, body: bytes, signature: str) -> bool:
        return False


def get_billing_provider(settings: Settings) -> BillingProvider:
    if settings.billing_provider == "razorpay":
        return RazorpayProvider(settings)
    return MorStubProvider()
