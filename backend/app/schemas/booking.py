from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class LockSeatsRequest(BaseModel):
    seat_ids: List[str] = Field(min_length=1, max_length=10)


class LockSeatsResponse(BaseModel):
    show_id: str
    lock_token: str
    seat_ids: List[str]
    seat_codes: List[str]
    expires_at: datetime


class QuoteRequest(BaseModel):
    show_id: str
    seat_ids: List[str] = Field(min_length=1, max_length=10)
    coupon_code: Optional[str] = None


class PricingBreakdown(BaseModel):
    base_amount: Decimal
    convenience_fee: Decimal
    ticket_gst_amount: Decimal
    fee_gst_amount: Decimal
    gst_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    coupon_code: Optional[str] = None
    coupon_applied: bool = False
    coupon_message: Optional[str] = None
    seats: List[Dict[str, Any]]


class CreateBookingRequest(BaseModel):
    show_id: str
    seat_ids: List[str] = Field(min_length=1, max_length=10)
    lock_token: str
    coupon_code: Optional[str] = None


class BookingOut(BaseModel):
    id: str
    booking_code: str
    theatre_id: str
    show_id: str
    user_id: str
    status: str
    seat_codes: List[str]
    seat_snapshot: List[Dict[str, Any]]
    base_amount: Decimal
    convenience_fee: Decimal
    ticket_gst_amount: Decimal
    fee_gst_amount: Decimal
    gst_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    coupon_code: Optional[str] = None
    invoice_number: Optional[str] = None
    qr_token: Optional[str] = None
    qr_used: bool
    qr_used_at: Optional[datetime] = None
    lock_expires_at: datetime
    confirmed_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    cancellation_reason: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CreateOrderRequest(BaseModel):
    booking_id: str
    idempotency_key: str = Field(min_length=8, max_length=100)


class RazorpayOrderResponse(BaseModel):
    booking_id: str
    razorpay_order_id: str
    razorpay_key_id: str
    amount_paise: int
    currency: str
    booking_code: str


class VerifyPaymentRequest(BaseModel):
    booking_id: str
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str


class CancelBookingRequest(BaseModel):
    reason: str = Field(default="Customer requested cancellation", max_length=255)


class CouponCreate(BaseModel):
    code: str = Field(min_length=3, max_length=40)
    description: str = Field(default="", max_length=255)
    discount_type: str = Field(default="percentage", pattern="^(percentage|flat)$")
    discount_value: Decimal = Field(gt=0)
    max_discount: Optional[Decimal] = Field(default=None, ge=0)
    min_order_amount: Decimal = Field(default=Decimal("0.00"), ge=0)
    valid_from: datetime
    valid_until: datetime
    usage_limit: Optional[int] = Field(default=None, ge=1)


class CouponOut(BaseModel):
    id: str
    theatre_id: str
    code: str
    description: str
    discount_type: str
    discount_value: Decimal
    max_discount: Optional[Decimal] = None
    min_order_amount: Decimal
    valid_from: datetime
    valid_until: datetime
    usage_limit: Optional[int] = None
    used_count: int
    is_active: bool

    model_config = {"from_attributes": True}


class QRScanRequest(BaseModel):
    qr_code: str = Field(min_length=4, max_length=500)
    mark_used: bool = True


class QRScanResponse(BaseModel):
    valid: bool
    status: str  # valid_entry | already_used | cancelled | invalid | wrong_theatre | expired_or_unpaid
    message: str
    booking_code: Optional[str] = None
    movie_title: Optional[str] = None
    screen_name: Optional[str] = None
    show_time: Optional[datetime] = None
    seat_codes: List[str] = []
    customer_name: Optional[str] = None
    used_at: Optional[datetime] = None
