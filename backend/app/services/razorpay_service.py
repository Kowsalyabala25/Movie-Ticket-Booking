import hashlib
import hmac
from decimal import Decimal
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
import razorpay

from app.core.config import get_settings


class RazorpayService:
    def __init__(self):
        self.settings = get_settings()

    def _client(self) -> razorpay.Client:
        if not self.settings.is_razorpay_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Razorpay payment gateway is not configured. Set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in backend .env.",
            )
        return razorpay.Client(auth=(self.settings.RAZORPAY_KEY_ID, self.settings.RAZORPAY_KEY_SECRET))

    def create_order(
        self,
        amount_inr: Decimal,
        receipt: str,
        notes: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        client = self._client()
        amount_paise = int((amount_inr * Decimal("100")).to_integral_value())
        payload = {
            "amount": amount_paise,
            "currency": "INR",
            "receipt": receipt[:40],
            "payment_capture": 1,
            "notes": notes or {},
        }
        return client.order.create(data=payload)

    def verify_payment_signature(
        self,
        razorpay_order_id: str,
        razorpay_payment_id: str,
        razorpay_signature: str,
    ) -> bool:
        if not self.settings.RAZORPAY_KEY_SECRET:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAZORPAY_KEY_SECRET is not configured.",
            )
        message = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
        expected = hmac.new(
            self.settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            message,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, razorpay_signature)

    def verify_webhook_signature(self, raw_body: bytes, signature: str) -> bool:
        if not self.settings.RAZORPAY_WEBHOOK_SECRET:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="RAZORPAY_WEBHOOK_SECRET is not configured.",
            )
        expected = hmac.new(
            self.settings.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
            raw_body,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    def fetch_payment(self, razorpay_payment_id: str) -> Dict[str, Any]:
        client = self._client()
        return client.payment.fetch(razorpay_payment_id)

    def create_refund(self, razorpay_payment_id: str, amount_inr: Decimal, notes: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        client = self._client()
        amount_paise = int((amount_inr * Decimal("100")).to_integral_value())
        return client.payment.refund(
            razorpay_payment_id,
            {
                "amount": amount_paise,
                "speed": "normal",
                "notes": notes or {},
            },
        )
