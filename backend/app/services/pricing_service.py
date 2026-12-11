from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models import Coupon, Seat, Show, Theatre
from app.schemas.booking import PricingBreakdown


TWO_PLACES = Decimal("0.01")


def q2(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def resolve_seat_price(seat: Seat, show: Show) -> Decimal:
    if show.category_prices and seat.category in show.category_prices:
        return q2(Decimal(str(show.category_prices[seat.category])))
    return q2(Decimal(str(seat.default_price)))


def _ensure_aware(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        from datetime import timezone
        return dt.replace(tzinfo=timezone.utc)
    return dt


def calculate_booking_pricing(
    db: Session,
    theatre: Theatre,
    show: Show,
    seats: List[Seat],
    coupon_code: Optional[str] = None,
) -> Tuple[PricingBreakdown, Optional[Coupon]]:
    seat_items: List[Dict[str, Any]] = []
    base_amount = Decimal("0.00")
    ticket_gst_amount = Decimal("0.00")

    below_rate = Decimal(str(theatre.ticket_gst_below_100_rate)) / Decimal("100")
    above_rate = Decimal(str(theatre.ticket_gst_above_100_rate)) / Decimal("100")

    for seat in seats:
        price = resolve_seat_price(seat, show)
        base_amount += price
        gst_rate = below_rate if price <= Decimal("100.00") else above_rate
        seat_gst = q2(price * gst_rate)
        ticket_gst_amount += seat_gst
        seat_items.append({
            "seat_id": seat.id,
            "seat_code": seat.seat_code,
            "row_label": seat.row_label,
            "col_number": seat.col_number,
            "category": seat.category,
            "unit_price": float(price),
            "gst_rate_pct": float(gst_rate * 100),
            "gst_amount": float(seat_gst),
        })

    base_amount = q2(base_amount)
    ticket_gst_amount = q2(ticket_gst_amount)

    # Convenience fee (per booking percentage or per-ticket/fixed)
    if theatre.convenience_fee_type == "fixed":
        convenience_fee = q2(Decimal(str(theatre.convenience_fee_value)) * len(seats))
    else:
        convenience_fee = q2(base_amount * Decimal(str(theatre.convenience_fee_value)) / Decimal("100"))

    fee_gst_rate = Decimal(str(theatre.convenience_fee_gst_rate)) / Decimal("100")
    fee_gst_amount = q2(convenience_fee * fee_gst_rate)

    # Coupon validation & discount
    discount_amount = Decimal("0.00")
    applied_coupon: Optional[Coupon] = None
    coupon_applied = False
    coupon_message: Optional[str] = None

    if coupon_code:
        normalized = coupon_code.strip().upper()
        coupon = (
            db.query(Coupon)
            .filter(Coupon.theatre_id == theatre.id, Coupon.code == normalized, Coupon.is_active.is_(True))
            .first()
        )
        now = utc_now()
        if not coupon:
            coupon_message = "Invalid coupon code for this theatre."
        elif now < _ensure_aware(coupon.valid_from) or now > _ensure_aware(coupon.valid_until):
            coupon_message = "This coupon has expired or is not active yet."
        elif coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
            coupon_message = "This coupon has reached its usage limit."
        elif base_amount < Decimal(str(coupon.min_order_amount)):
            coupon_message = f"Minimum ticket subtotal of ₹{coupon.min_order_amount} required."
        else:
            if coupon.discount_type == "flat":
                discount_amount = q2(Decimal(str(coupon.discount_value)))
            else:
                discount_amount = q2(base_amount * Decimal(str(coupon.discount_value)) / Decimal("100"))
                if coupon.max_discount is not None:
                    discount_amount = min(discount_amount, q2(Decimal(str(coupon.max_discount))))
            discount_amount = min(discount_amount, base_amount)
            applied_coupon = coupon
            coupon_applied = True
            coupon_message = f"Coupon {coupon.code} applied (-₹{discount_amount})."

    # Recompute ticket GST proportionally if discount applied to base ticket value
    if discount_amount > Decimal("0.00") and base_amount > Decimal("0.00"):
        discount_ratio = (base_amount - discount_amount) / base_amount
        ticket_gst_amount = q2(ticket_gst_amount * discount_ratio)

    gst_amount = q2(ticket_gst_amount + fee_gst_amount)
    total_amount = q2(max(Decimal("0.00"), base_amount - discount_amount + convenience_fee + gst_amount))

    breakdown = PricingBreakdown(
        base_amount=base_amount,
        convenience_fee=convenience_fee,
        ticket_gst_amount=ticket_gst_amount,
        fee_gst_amount=fee_gst_amount,
        gst_amount=gst_amount,
        discount_amount=discount_amount,
        total_amount=total_amount,
        coupon_code=applied_coupon.code if applied_coupon else (coupon_code.strip().upper() if coupon_code else None),
        coupon_applied=coupon_applied,
        coupon_message=coupon_message,
        seats=seat_items,
    )
    return breakdown, applied_coupon
