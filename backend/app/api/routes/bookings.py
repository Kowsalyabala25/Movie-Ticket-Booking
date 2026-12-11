import secrets
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import utc_now
from app.models import Booking, Movie, Payment, Refund, Screen, Seat, Show, Theatre, User
from app.schemas.booking import (
    BookingOut,
    CancelBookingRequest,
    CreateBookingRequest,
    LockSeatsRequest,
    LockSeatsResponse,
    PricingBreakdown,
    QuoteRequest,
)
from app.services.pricing_service import calculate_booking_pricing
from app.services.razorpay_service import RazorpayService
from app.services.seat_lock_service import (
    initialize_show_seat_states,
    lock_seats_atomic,
    release_booking_seats,
    release_expired_locks,
    verify_and_attach_booking_to_locks,
)
from app.services.ticket_pdf_service import generate_qr_png_bytes, generate_ticket_and_gst_invoice_pdf

router = APIRouter(prefix="/bookings", tags=["Bookings & Tickets"])


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _gen_booking_code() -> str:
    stamp = utc_now().strftime("%Y%m%d")
    rand_part = secrets.token_hex(3).upper()
    return f"CW-{stamp}-{rand_part}"


@router.post("/shows/{show_id}/lock-seats", response_model=LockSeatsResponse)
def lock_seats(
    show_id: str,
    payload: LockSeatsRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    show = db.query(Show).filter(Show.id == show_id, Show.status == "scheduled").first()
    if not show:
        raise HTTPException(status_code=404, detail="Show not found or no longer active.")
    if _aware(show.start_time) <= utc_now():
        raise HTTPException(status_code=400, detail="Bookings are closed as this show has already started.")

    initialize_show_seat_states(db, show)
    release_expired_locks(db, show.id)
    lock_token, seats, expires_at = lock_seats_atomic(db, show, payload.seat_ids, user.id)
    db.commit()

    return LockSeatsResponse(
        show_id=show.id,
        lock_token=lock_token,
        seat_ids=[s.id for s in seats],
        seat_codes=[s.seat_code for s in seats],
        expires_at=expires_at,
    )


@router.post("/quote", response_model=PricingBreakdown)
def quote_pricing(
    payload: QuoteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    show = db.query(Show).filter(Show.id == payload.show_id).first()
    if not show:
        raise HTTPException(status_code=404, detail="Show not found.")
    theatre = db.query(Theatre).filter(Theatre.id == show.theatre_id).first()
    seats = db.query(Seat).filter(Seat.id.in_(payload.seat_ids), Seat.screen_id == show.screen_id).all()
    if len(seats) != len(set(payload.seat_ids)):
        raise HTTPException(status_code=400, detail="One or more invalid seats.")
    seats.sort(key=lambda s: (s.row_label, s.col_number))

    breakdown, _ = calculate_booking_pricing(db, theatre, show, seats, payload.coupon_code)
    return breakdown


@router.post("", response_model=BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: CreateBookingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    show = db.query(Show).filter(Show.id == payload.show_id, Show.status == "scheduled").first()
    if not show:
        raise HTTPException(status_code=404, detail="Show not found.")
    if _aware(show.start_time) <= utc_now():
        raise HTTPException(status_code=400, detail="Show has already started.")

    theatre = db.query(Theatre).filter(Theatre.id == show.theatre_id).first()

    # Check if user already created a pending booking with this exact lock_token
    existing = (
        db.query(Booking)
        .filter(
            Booking.user_id == user.id,
            Booking.show_id == show.id,
            Booking.status == "pending_payment",
        )
        .order_by(Booking.created_at.desc())
        .all()
    )
    requested_codes_set = set()
    requested_seats = db.query(Seat).filter(Seat.id.in_(payload.seat_ids)).all()
    for s in requested_seats:
        requested_codes_set.add(s.seat_code)

    normalized_coupon = payload.coupon_code.strip().upper() if payload.coupon_code else None
    for b in existing:
        if set(b.seat_codes or []) == requested_codes_set and _aware(b.lock_expires_at) > utc_now():
            if b.coupon_code == normalized_coupon:
                return b
            # Coupon changed while still pending_payment: verify lock and recompute pricing
            seats, lock_exp = verify_and_attach_booking_to_locks(
                db=db,
                show_id=show.id,
                seat_ids=payload.seat_ids,
                user_id=user.id,
                lock_token=payload.lock_token,
                booking_id=b.id,
            )
            breakdown, applied_coupon = calculate_booking_pricing(db, theatre, show, seats, payload.coupon_code)
            if payload.coupon_code and not breakdown.coupon_applied:
                db.rollback()
                raise HTTPException(status_code=400, detail=breakdown.coupon_message or "Invalid coupon code.")
            b.seat_snapshot = breakdown.seats
            b.base_amount = breakdown.base_amount
            b.convenience_fee = breakdown.convenience_fee
            b.ticket_gst_amount = breakdown.ticket_gst_amount
            b.fee_gst_amount = breakdown.fee_gst_amount
            b.gst_amount = breakdown.gst_amount
            b.discount_amount = breakdown.discount_amount
            b.total_amount = breakdown.total_amount
            b.coupon_id = applied_coupon.id if applied_coupon else None
            b.coupon_code = applied_coupon.code if applied_coupon else None
            b.lock_expires_at = lock_exp
            db.commit()
            db.refresh(b)
            return b

    booking_code = _gen_booking_code()
    temp_booking = Booking(
        booking_code=booking_code,
        theatre_id=theatre.id,
        show_id=show.id,
        user_id=user.id,
        status="pending_payment",
        seat_codes=[],
        seat_snapshot=[],
        base_amount=Decimal("0.00"),
        convenience_fee=Decimal("0.00"),
        ticket_gst_amount=Decimal("0.00"),
        fee_gst_amount=Decimal("0.00"),
        gst_amount=Decimal("0.00"),
        discount_amount=Decimal("0.00"),
        total_amount=Decimal("0.00"),
        lock_expires_at=utc_now() + timedelta(minutes=10),
    )
    db.add(temp_booking)
    db.flush()

    seats, lock_exp = verify_and_attach_booking_to_locks(
        db=db,
        show_id=show.id,
        seat_ids=payload.seat_ids,
        user_id=user.id,
        lock_token=payload.lock_token,
        booking_id=temp_booking.id,
    )

    breakdown, applied_coupon = calculate_booking_pricing(db, theatre, show, seats, payload.coupon_code)
    if payload.coupon_code and not breakdown.coupon_applied:
        db.rollback()
        raise HTTPException(status_code=400, detail=breakdown.coupon_message or "Invalid coupon code.")

    temp_booking.seat_codes = [s.seat_code for s in seats]
    temp_booking.seat_snapshot = breakdown.seats
    temp_booking.base_amount = breakdown.base_amount
    temp_booking.convenience_fee = breakdown.convenience_fee
    temp_booking.ticket_gst_amount = breakdown.ticket_gst_amount
    temp_booking.fee_gst_amount = breakdown.fee_gst_amount
    temp_booking.gst_amount = breakdown.gst_amount
    temp_booking.discount_amount = breakdown.discount_amount
    temp_booking.total_amount = breakdown.total_amount
    temp_booking.coupon_id = applied_coupon.id if applied_coupon else None
    temp_booking.coupon_code = applied_coupon.code if applied_coupon else None
    temp_booking.lock_expires_at = lock_exp

    db.commit()
    db.refresh(temp_booking)
    return temp_booking


@router.get("/my")
def my_bookings(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Booking, Show, Movie, Screen, Theatre)
        .join(Show, Show.id == Booking.show_id)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Booking.theatre_id)
        .filter(Booking.user_id == user.id)
        .order_by(Booking.created_at.desc())
        .all()
    )
    result = []
    for booking, show, movie, screen, theatre in rows:
        payment = (
            db.query(Payment)
            .filter(Payment.booking_id == booking.id)
            .order_by(Payment.created_at.desc())
            .first()
        )
        refund = (
            db.query(Refund)
            .filter(Refund.booking_id == booking.id)
            .order_by(Refund.created_at.desc())
            .first()
        )
        result.append({
            "booking": BookingOut.model_validate(booking),
            "movie_title": movie.title,
            "poster_url": movie.poster_url,
            "certificate": movie.certificate,
            "language": show.language,
            "format": show.format,
            "show_time": show.start_time,
            "screen_name": screen.name,
            "theatre_name": theatre.name,
            "theatre_city": theatre.city,
            "cancellation_allowed": theatre.cancellation_allowed,
            "cancellation_cutoff_hours": theatre.cancellation_cutoff_hours,
            "payment_status": payment.status if payment else None,
            "payment_method": payment.method if payment else None,
            "razorpay_payment_id": payment.razorpay_payment_id if payment else None,
            "refund_amount": float(refund.amount) if refund else None,
            "refund_status": refund.status if refund else None,
        })
    return result


def _get_authorized_booking(booking_id: str, user: User, db: Session) -> Booking:
    booking = db.query(Booking).filter(Booking.id == booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if booking.user_id == user.id or user.role == "super_admin":
        return booking
    if user.role in ("theatre_admin", "staff") and user.theatre_id == booking.theatre_id:
        return booking
    raise HTTPException(status_code=403, detail="Not authorized to access this booking.")


@router.get("/{booking_id}")
def get_booking_detail(booking_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    booking = _get_authorized_booking(booking_id, user, db)
    show = db.query(Show).filter(Show.id == booking.show_id).first()
    movie = db.query(Movie).filter(Movie.id == show.movie_id).first()
    screen = db.query(Screen).filter(Screen.id == show.screen_id).first()
    theatre = db.query(Theatre).filter(Theatre.id == booking.theatre_id).first()
    payment = db.query(Payment).filter(Payment.booking_id == booking.id).order_by(Payment.created_at.desc()).first()
    return {
        "booking": BookingOut.model_validate(booking),
        "movie_title": movie.title,
        "poster_url": movie.poster_url,
        "certificate": movie.certificate,
        "language": show.language,
        "format": show.format,
        "show_time": show.start_time,
        "screen_name": screen.name,
        "theatre_name": theatre.name,
        "theatre_address": f"{theatre.address}, {theatre.city}",
        "theatre_gstin": theatre.gstin,
        "support_email": theatre.support_email,
        "support_phone": theatre.support_phone,
        "payment_status": payment.status if payment else None,
        "razorpay_payment_id": payment.razorpay_payment_id if payment else None,
    }


@router.get("/{booking_id}/ticket-pdf")
def download_ticket_pdf(booking_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    booking = _get_authorized_booking(booking_id, user, db)
    if booking.status != "confirmed":
        raise HTTPException(status_code=400, detail="PDF ticket is available only for confirmed bookings.")

    show = db.query(Show).filter(Show.id == booking.show_id).first()
    movie = db.query(Movie).filter(Movie.id == show.movie_id).first()
    screen = db.query(Screen).filter(Screen.id == show.screen_id).first()
    theatre = db.query(Theatre).filter(Theatre.id == booking.theatre_id).first()
    customer = db.query(User).filter(User.id == booking.user_id).first()

    pdf_bytes = generate_ticket_and_gst_invoice_pdf(booking, theatre, show, movie, screen, customer)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{booking.booking_code}-ticket.pdf"'},
    )


@router.get("/{booking_id}/qr")
def download_ticket_qr(booking_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    booking = _get_authorized_booking(booking_id, user, db)
    if booking.status != "confirmed" or not booking.qr_token:
        raise HTTPException(status_code=400, detail="QR code is available only for confirmed bookings.")

    png_bytes = generate_qr_png_bytes(booking.qr_token)
    return Response(content=png_bytes, media_type="image/png")


@router.post("/{booking_id}/cancel")
def cancel_booking(
    booking_id: str,
    payload: CancelBookingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    booking = _get_authorized_booking(booking_id, user, db)
    if booking.status in ("cancelled", "refunded"):
        raise HTTPException(status_code=400, detail="Booking is already cancelled.")

    if booking.qr_used:
        raise HTTPException(status_code=400, detail="Ticket has already been scanned for entry and cannot be cancelled.")

    # Pending payment cancellation just releases the locks
    if booking.status == "pending_payment":
        booking.status = "cancelled"
        booking.cancelled_at = utc_now()
        booking.cancellation_reason = payload.reason
        release_booking_seats(db, booking.id)
        db.commit()
        return {"message": "Pending booking cancelled and seats released.", "status": booking.status, "refund_amount": 0}

    theatre = db.query(Theatre).filter(Theatre.id == booking.theatre_id).first()
    show = db.query(Show).filter(Show.id == booking.show_id).first()

    # Calculate refund based on theatre refund policy (admin override refunds full paid amount; customer follows theatre policy)
    is_admin_override = user.role in ("theatre_admin", "super_admin")
    if is_admin_override:
        refund_amount = Decimal(str(booking.total_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    else:
        if not theatre.cancellation_allowed:
            raise HTTPException(status_code=400, detail="This theatre does not permit ticket cancellations.")
        cutoff_time = _aware(show.start_time) - timedelta(hours=theatre.cancellation_cutoff_hours)
        if utc_now() > cutoff_time:
            raise HTTPException(
                status_code=400,
                detail=f"Cancellations close {theatre.cancellation_cutoff_hours} hours prior to showtime.",
            )
        refundable_base = max(Decimal("0.00"), booking.base_amount - booking.discount_amount + booking.ticket_gst_amount)
        pct = Decimal(str(theatre.refund_percentage_before_cutoff))
        refund_amount = (refundable_base * pct / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    payment = (
        db.query(Payment)
        .filter(Payment.booking_id == booking.id, Payment.status == "captured")
        .first()
    )

    if payment and refund_amount > Decimal("0.00") and payment.razorpay_payment_id:
        rzp = RazorpayService()
        try:
            rzp_refund = rzp.create_refund(
                razorpay_payment_id=payment.razorpay_payment_id,
                amount_inr=refund_amount,
                notes={"booking_code": booking.booking_code, "reason": payload.reason},
            )
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Razorpay refund initiation failed: {exc}")

        refund_row = Refund(
            booking_id=booking.id,
            payment_id=payment.id,
            theatre_id=booking.theatre_id,
            razorpay_refund_id=rzp_refund.get("id"),
            amount=refund_amount,
            reason=payload.reason,
            status="processed" if rzp_refund.get("status") == "processed" else "pending",
            initiated_by_user_id=user.id,
            processed_at=utc_now() if rzp_refund.get("status") == "processed" else None,
        )
        db.add(refund_row)
        payment.status = "refunded" if refund_amount >= payment.amount else "partially_refunded"
        booking.status = "refunded"
    else:
        booking.status = "cancelled"

    booking.cancelled_at = utc_now()
    booking.cancellation_reason = payload.reason
    release_booking_seats(db, booking.id)
    db.commit()

    return {
        "message": "Booking cancelled and seats released.",
        "status": booking.status,
        "refund_amount": float(refund_amount),
    }
