from typing import Optional
from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_permission, resolve_admin_theatre_id
from app.core.database import get_db
from app.core.security import utc_now, verify_qr_signature
from app.models import Booking, Movie, Screen, Show, TicketScanLog, User
from app.schemas.booking import QRScanRequest, QRScanResponse

router = APIRouter(prefix="/scanner", tags=["QR Ticket Verification"])


@router.post("/verify", response_model=QRScanResponse)
def verify_qr_ticket(
    payload: QRScanRequest,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    staff: User = Depends(require_permission("scan_tickets")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(staff, x_theatre_id)
    raw = payload.qr_code.strip()

    # Supported QR format: CW1|<booking_code>|<theatre_id>|<hmac_sig> OR fallback lookup by booking_code
    booking: Optional[Booking] = None
    signature_valid = False

    if raw.startswith("CW1|"):
        parts = raw.split("|")
        if len(parts) == 4:
            _, b_code, _t_id, _sig = parts
            booking = db.execute(
                select(Booking).where(Booking.booking_code == b_code).with_for_update()
            ).scalar_one_or_none()
            if booking:
                signature_valid = verify_qr_signature(
                    raw, booking.id, booking.booking_code, booking.theatre_id, booking.show_id
                )
    else:
        # Staff manual entry of booking code
        booking = db.execute(
            select(Booking).where(Booking.booking_code == raw.upper()).with_for_update()
        ).scalar_one_or_none()
        if booking:
            signature_valid = True

    if not booking or not signature_valid:
        db.add(
            TicketScanLog(
                theatre_id=theatre_id,
                booking_id=booking.id if booking else None,
                scanned_by_staff_id=staff.id,
                qr_code_raw=raw,
                scan_result="invalid",
                notes="QR signature mismatch or booking code not found.",
            )
        )
        db.commit()
        return QRScanResponse(
            valid=False,
            status="invalid",
            message="Invalid or tampered QR ticket. Entry denied.",
        )

    if booking.theatre_id != theatre_id:
        db.add(
            TicketScanLog(
                theatre_id=theatre_id,
                booking_id=booking.id,
                scanned_by_staff_id=staff.id,
                qr_code_raw=raw,
                scan_result="wrong_theatre",
                notes="Ticket belongs to a different theatre.",
            )
        )
        db.commit()
        return QRScanResponse(
            valid=False,
            status="wrong_theatre",
            message="This ticket belongs to a different theatre property.",
            booking_code=booking.booking_code,
        )

    show = db.query(Show).filter(Show.id == booking.show_id).first()
    movie = db.query(Movie).filter(Movie.id == show.movie_id).first()
    screen = db.query(Screen).filter(Screen.id == show.screen_id).first()
    customer = db.query(User).filter(User.id == booking.user_id).first()

    if booking.status in ("cancelled", "refunded") or (show and show.status == "cancelled"):
        db.add(
            TicketScanLog(
                theatre_id=theatre_id,
                booking_id=booking.id,
                scanned_by_staff_id=staff.id,
                qr_code_raw=raw,
                scan_result="cancelled",
                notes=f"Booking status is {booking.status} (show status: {show.status if show else 'unknown'}).",
            )
        )
        db.commit()
        return QRScanResponse(
            valid=False,
            status="cancelled",
            message="Ticket or show is CANCELLED and no longer valid for entry.",
            booking_code=booking.booking_code,
            movie_title=movie.title,
            screen_name=screen.name,
            show_time=show.start_time,
            seat_codes=booking.seat_codes,
            customer_name=customer.full_name,
        )

    if booking.status != "confirmed":
        db.add(
            TicketScanLog(
                theatre_id=theatre_id,
                booking_id=booking.id,
                scanned_by_staff_id=staff.id,
                qr_code_raw=raw,
                scan_result="expired_or_unpaid",
                notes=f"Booking status is {booking.status}.",
            )
        )
        db.commit()
        return QRScanResponse(
            valid=False,
            status="expired_or_unpaid",
            message="Ticket payment is incomplete or expired.",
            booking_code=booking.booking_code,
        )

    if booking.qr_used:
        db.add(
            TicketScanLog(
                theatre_id=theatre_id,
                booking_id=booking.id,
                scanned_by_staff_id=staff.id,
                qr_code_raw=raw,
                scan_result="already_used",
                notes=f"Already scanned at {booking.qr_used_at}.",
            )
        )
        db.commit()
        return QRScanResponse(
            valid=False,
            status="already_used",
            message=f"DUPLICATE ENTRY BLOCKED: Ticket already scanned at {booking.qr_used_at}.",
            booking_code=booking.booking_code,
            movie_title=movie.title,
            screen_name=screen.name,
            show_time=show.start_time,
            seat_codes=booking.seat_codes,
            customer_name=customer.full_name,
            used_at=booking.qr_used_at,
        )

    if payload.mark_used:
        booking.qr_used = True
        booking.qr_used_at = utc_now()
        booking.qr_used_by_staff_id = staff.id

    db.add(
        TicketScanLog(
            theatre_id=theatre_id,
            booking_id=booking.id,
            scanned_by_staff_id=staff.id,
            qr_code_raw=raw,
            scan_result="valid_entry",
            notes="Verified and admitted.",
        )
    )
    db.commit()

    return QRScanResponse(
        valid=True,
        status="valid_entry",
        message="VALID TICKET — Entry Granted.",
        booking_code=booking.booking_code,
        movie_title=movie.title,
        screen_name=screen.name,
        show_time=show.start_time,
        seat_codes=booking.seat_codes,
        customer_name=customer.full_name,
        used_at=booking.qr_used_at,
    )


@router.get("/logs")
def get_scan_logs(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    staff: User = Depends(require_permission("scan_tickets")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(staff, x_theatre_id)
    logs = (
        db.query(TicketScanLog)
        .filter(TicketScanLog.theatre_id == theatre_id)
        .order_by(TicketScanLog.scanned_at.desc())
        .limit(50)
        .all()
    )
    return logs
