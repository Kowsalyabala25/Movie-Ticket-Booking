import asyncio
import logging
from datetime import timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.core.security import utc_now
from app.models import Booking, Payment, ShowSeatState

logger = logging.getLogger("cinewave.jobs")


def _aware(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def cleanup_expired_locks_and_bookings(db: Session) -> dict[str, int]:
    now = utc_now()

    # Use skip_locked=True on PostgreSQL so multiple workers/crons never block each other
    locked_stmt = (
        select(ShowSeatState)
        .where(
            ShowSeatState.status == "locked",
            ShowSeatState.lock_expires_at.is_not(None),
            ShowSeatState.lock_expires_at < now,
        )
        .with_for_update(skip_locked=True)
    )
    expired_seats = list(db.execute(locked_stmt).scalars().all())
    released_seats = 0
    for st in expired_seats:
        exp = _aware(st.lock_expires_at)
        if exp and exp < now:
            st.status = "available"
            st.locked_by_user_id = None
            st.lock_token = None
            st.lock_expires_at = None
            st.booking_id = None
            released_seats += 1

    booking_stmt = (
        select(Booking)
        .where(
            Booking.status == "pending_payment",
            Booking.lock_expires_at < now,
        )
        .with_for_update(skip_locked=True)
    )
    expired_bookings_rows = list(db.execute(booking_stmt).scalars().all())
    expired_bookings = 0
    for b in expired_bookings_rows:
        has_captured = (
            db.query(Payment)
            .filter(Payment.booking_id == b.id, Payment.status == "captured")
            .first()
        )
        if not has_captured:
            b.status = "expired"
            expired_bookings += 1

    if released_seats or expired_bookings:
        db.commit()
        logger.info(
            "Expired seat-lock sweep completed: released_seats=%d expired_bookings=%d",
            released_seats,
            expired_bookings,
        )
    else:
        db.rollback()

    return {
        "released_seats": released_seats,
        "expired_bookings": expired_bookings,
    }


async def seat_lock_cleanup_loop(stop_event: asyncio.Event) -> None:
    settings = get_settings()
    interval = max(15, settings.SEAT_LOCK_CLEANUP_INTERVAL_SECONDS)
    logger.info("Seat-lock cleanup background worker started (interval=%ds)", interval)

    while not stop_event.is_set():
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
            break
        except asyncio.TimeoutError:
            pass

        db = SessionLocal()
        try:
            cleanup_expired_locks_and_bookings(db)
        except Exception:
            logger.exception("Error during automatic expired seat-lock cleanup")
            db.rollback()
        finally:
            db.close()

    logger.info("Seat-lock cleanup background worker stopped")
