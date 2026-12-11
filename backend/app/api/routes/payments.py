import json
from datetime import timezone
from decimal import Decimal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import sign_qr_payload, utc_now
from app.models import Booking, Coupon, Movie, Payment, Refund, Screen, Show, Theatre, User
from app.schemas.booking import (
    BookingOut,
    CreateOrderRequest,
    RazorpayOrderResponse,
    VerifyPaymentRequest,
)
from app.services.notification_service import dispatch_booking_confirmation
from app.services.razorpay_service import RazorpayService
from app.services.seat_lock_service import mark_booking_seats_booked
from app.services.ticket_pdf_service import generate_ticket_and_gst_invoice_pdf

router = APIRouter(prefix="/payments", tags=["Payments & Razorpay"])
IST = ZoneInfo("Asia/Kolkata")


def _aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _finalize_confirmed_booking(db: Session, booking: Booking, payment: Payment, rzp_payment_id: str, method: str | None) -> dict:
    if booking.status == "confirmed":
        return {"already_confirmed": True}

    booking.status = "confirmed"
    booking.confirmed_at = utc_now()
    booking.qr_token = sign_qr_payload(booking.id, booking.booking_code, booking.theatre_id, booking.show_id)
    if not booking.invoice_number:
        short_id = booking.id.split("-")[0].upper()
        booking.invoice_number = f"INV/CW/{utc_now().strftime('%Y%m')}/{short_id}"

    payment.razorpay_payment_id = rzp_payment_id
    payment.status = "captured"
    if method:
        payment.method = method

    mark_booking_seats_booked(db, booking.id, booking.show_id, booking.seat_codes, user_id=booking.user_id)

    if booking.coupon_id:
        coupon = db.query(Coupon).filter(Coupon.id == booking.coupon_id).first()
        if coupon:
            coupon.used_count += 1

    db.flush()

    theatre = db.query(Theatre).filter(Theatre.id == booking.theatre_id).first()
    show = db.query(Show).filter(Show.id == booking.show_id).first()
    movie = db.query(Movie).filter(Movie.id == show.movie_id).first()
    screen = db.query(Screen).filter(Screen.id == show.screen_id).first()
    customer = db.query(User).filter(User.id == booking.user_id).first()

    pdf_bytes = generate_ticket_and_gst_invoice_pdf(booking, theatre, show, movie, screen, customer)
    show_dt = show.start_time.astimezone(IST) if show.start_time.tzinfo else show.start_time
    notification_result = dispatch_booking_confirmation(
        to_email=customer.email,
        to_phone=customer.phone,
        customer_name=customer.full_name,
        theatre_name=theatre.name,
        movie_title=movie.title,
        screen_name=screen.name,
        show_time_str=show_dt.strftime("%d %b %Y, %I:%M %p IST"),
        seat_codes=booking.seat_codes,
        booking_code=booking.booking_code,
        total_amount=f"{booking.total_amount:.2f}",
        pdf_bytes=pdf_bytes,
    )
    return {"already_confirmed": False, "notifications": notification_result}


@router.post("/create-order", response_model=RazorpayOrderResponse)
def create_razorpay_order(
    payload: CreateOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    booking = db.query(Booking).filter(Booking.id == payload.booking_id, Booking.user_id == user.id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.status == "confirmed":
        raise HTTPException(status_code=409, detail="Booking is already paid and confirmed.")
    if booking.status != "pending_payment":
        raise HTTPException(status_code=400, detail=f"Cannot pay for booking in '{booking.status}' state.")
    if _aware(booking.lock_expires_at) < utc_now():
        booking.status = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="Seat hold expired. Please select seats again.")

    # Idempotency guard: return existing order if same idempotency_key or existing active order with matching amount
    existing_payment = (
        db.query(Payment)
        .filter(
            (Payment.idempotency_key == payload.idempotency_key)
            | ((Payment.booking_id == booking.id) & (Payment.status == "created"))
        )
        .first()
    )
    if existing_payment:
        if existing_payment.amount == booking.total_amount:
            return RazorpayOrderResponse(
                booking_id=booking.id,
                razorpay_order_id=existing_payment.razorpay_order_id,
                razorpay_key_id=settings.RAZORPAY_KEY_ID,
                amount_paise=int((existing_payment.amount * Decimal("100")).to_integral_value()),
                currency=existing_payment.currency,
                booking_code=booking.booking_code,
            )
        existing_payment.status = "failed"
        db.flush()

    rzp = RazorpayService()
    try:
        order = rzp.create_order(
            amount_inr=booking.total_amount,
            receipt=booking.booking_code,
            notes={
                "booking_id": booking.id,
                "booking_code": booking.booking_code,
                "theatre_id": booking.theatre_id,
                "user_id": user.id,
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Razorpay order creation failed: {exc}")

    payment = Payment(
        booking_id=booking.id,
        theatre_id=booking.theatre_id,
        idempotency_key=payload.idempotency_key,
        razorpay_order_id=order["id"],
        amount=booking.total_amount,
        currency="INR",
        status="created",
        raw_payload=order,
    )
    db.add(payment)
    db.commit()

    return RazorpayOrderResponse(
        booking_id=booking.id,
        razorpay_order_id=order["id"],
        razorpay_key_id=settings.RAZORPAY_KEY_ID,
        amount_paise=order["amount"],
        currency="INR",
        booking_code=booking.booking_code,
    )


@router.post("/verify")
def verify_payment(
    payload: VerifyPaymentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = db.execute(
        select(Booking).where(Booking.id == payload.booking_id, Booking.user_id == user.id).with_for_update()
    ).scalar_one_or_none()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")

    payment = db.execute(
        select(Payment)
        .where(Payment.booking_id == booking.id, Payment.razorpay_order_id == payload.razorpay_order_id)
        .with_for_update()
    ).scalar_one_or_none()
    if not payment:
        raise HTTPException(status_code=404, detail="Payment order record not found.")

    if payment.status == "captured" and booking.status == "confirmed":
        return {"booking": BookingOut.model_validate(booking), "already_confirmed": True}

    # Prevent duplicate payment ID reuse across bookings
    dup = (
        db.query(Payment)
        .filter(Payment.razorpay_payment_id == payload.razorpay_payment_id, Payment.id != payment.id)
        .first()
    )
    if dup:
        raise HTTPException(status_code=409, detail="Duplicate Razorpay payment ID detected.")

    rzp = RazorpayService()
    if not rzp.verify_payment_signature(
        razorpay_order_id=payload.razorpay_order_id,
        razorpay_payment_id=payload.razorpay_payment_id,
        razorpay_signature=payload.razorpay_signature,
    ):
        payment.status = "failed"
        db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid Razorpay payment signature.")

    method = None
    try:
        rzp_details = rzp.fetch_payment(payload.razorpay_payment_id)
        method = rzp_details.get("method")
        payment.raw_payload = rzp_details
    except Exception:
        # Signature was already cryptographically verified via HMAC-SHA256
        pass

    payment.razorpay_signature = payload.razorpay_signature
    result = _finalize_confirmed_booking(db, booking, payment, payload.razorpay_payment_id, method)
    db.commit()
    db.refresh(booking)
    return {
        "booking": BookingOut.model_validate(booking),
        **result,
    }


@router.post("/webhook")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    db: Session = Depends(get_db),
):
    if not x_razorpay_signature:
        raise HTTPException(status_code=400, detail="Missing X-Razorpay-Signature header.")

    raw_body = await request.body()
    rzp = RazorpayService()
    if not rzp.verify_webhook_signature(raw_body, x_razorpay_signature):
        raise HTTPException(status_code=400, detail="Invalid webhook signature.")

    event = json.loads(raw_body.decode("utf-8"))
    event_type = event.get("event")
    payload_data = event.get("payload", {})

    if event_type == "payment.captured":
        entity = payload_data.get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment_id = entity.get("id")
        method = entity.get("method")
        payment = db.query(Payment).filter(Payment.razorpay_order_id == order_id).first()
        if payment:
            booking = db.query(Booking).filter(Booking.id == payment.booking_id).first()
            if booking and booking.status != "confirmed":
                payment.raw_payload = entity
                _finalize_confirmed_booking(db, booking, payment, payment_id, method)
                db.commit()

    elif event_type == "payment.failed":
        entity = payload_data.get("payment", {}).get("entity", {})
        order_id = entity.get("order_id")
        payment = db.query(Payment).filter(Payment.razorpay_order_id == order_id).first()
        if payment and payment.status != "captured":
            payment.status = "failed"
            payment.raw_payload = entity
            db.commit()

    elif event_type == "refund.processed":
        entity = payload_data.get("refund", {}).get("entity", {})
        refund_id = entity.get("id")
        refund = db.query(Refund).filter(Refund.razorpay_refund_id == refund_id).first()
        if refund:
            refund.status = "processed"
            refund.processed_at = utc_now()
            db.commit()

    return {"status": "ok"}
