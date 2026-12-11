import secrets
from datetime import timedelta, timezone
from typing import List, Tuple
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import utc_now
from app.models import Seat, Show, ShowSeatState


def _aware(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def initialize_show_seat_states(db: Session, show: Show) -> None:
    seats = db.query(Seat).filter(Seat.screen_id == show.screen_id, Seat.is_active.is_(True), Seat.is_aisle.is_(False)).all()
    existing = {
        row[0]
        for row in db.query(ShowSeatState.seat_id).filter(ShowSeatState.show_id == show.id).all()
    }
    new_states = [
        ShowSeatState(show_id=show.id, seat_id=seat.id, status="available")
        for seat in seats
        if seat.id not in existing
    ]
    if new_states:
        db.add_all(new_states)
        db.flush()


def release_expired_locks(db: Session, show_id: str) -> None:
    now = utc_now()
    locked_states = (
        db.query(ShowSeatState)
        .filter(ShowSeatState.show_id == show_id, ShowSeatState.status == "locked")
        .all()
    )
    for st in locked_states:
        exp = _aware(st.lock_expires_at)
        if exp and exp < now:
            st.status = "available"
            st.locked_by_user_id = None
            st.lock_token = None
            st.lock_expires_at = None
            st.booking_id = None


def lock_seats_atomic(
    db: Session,
    show: Show,
    seat_ids: List[str],
    user_id: str,
) -> Tuple[str, List[Seat], object]:
    settings = get_settings()
    now = utc_now()
    expires_at = now + timedelta(minutes=settings.SEAT_LOCK_MINUTES)
    unique_seat_ids = list(dict.fromkeys(seat_ids))

    # Row-level lock on PostgreSQL (SELECT ... FOR UPDATE) prevents concurrent double-booking
    stmt = (
        select(ShowSeatState)
        .where(
            ShowSeatState.show_id == show.id,
            ShowSeatState.seat_id.in_(unique_seat_ids),
        )
        .order_by(ShowSeatState.seat_id)
        .with_for_update()
    )
    states = list(db.execute(stmt).scalars().all())
    if len(states) != len(unique_seat_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more selected seats do not exist or are inactive for this show.",
        )

    for st in states:
        exp = _aware(st.lock_expires_at)
        if st.status == "booked":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="One or more selected seats are already booked.",
            )
        if st.status == "locked" and exp and exp >= now and st.locked_by_user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="One or more selected seats are currently held by another customer.",
            )

    lock_token = secrets.token_urlsafe(24)
    for st in states:
        st.status = "locked"
        st.locked_by_user_id = user_id
        st.lock_token = lock_token
        st.lock_expires_at = expires_at

    seats = db.query(Seat).filter(Seat.id.in_(unique_seat_ids)).all()
    seats.sort(key=lambda s: (s.row_label, s.col_number))
    db.flush()
    return lock_token, seats, expires_at


def verify_and_attach_booking_to_locks(
    db: Session,
    show_id: str,
    seat_ids: List[str],
    user_id: str,
    lock_token: str,
    booking_id: str,
) -> Tuple[List[Seat], object]:
    now = utc_now()
    unique_seat_ids = list(dict.fromkeys(seat_ids))
    stmt = (
        select(ShowSeatState)
        .where(
            ShowSeatState.show_id == show_id,
            ShowSeatState.seat_id.in_(unique_seat_ids),
        )
        .order_by(ShowSeatState.seat_id)
        .with_for_update()
    )
    states = list(db.execute(stmt).scalars().all())
    if len(states) != len(unique_seat_ids):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid seats selected.")

    earliest_exp = None
    for st in states:
        exp = _aware(st.lock_expires_at)
        if st.status == "booked":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Selected seats are already booked.")
        if st.status != "locked" or st.locked_by_user_id != user_id or st.lock_token != lock_token:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Seat lock is invalid or owned by another session.")
        if not exp or exp < now:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Seat lock has expired. Please re-select seats.")
        if earliest_exp is None or exp < earliest_exp:
            earliest_exp = exp
        st.booking_id = booking_id

    seats = db.query(Seat).filter(Seat.id.in_(unique_seat_ids)).all()
    seats.sort(key=lambda s: (s.row_label, s.col_number))
    db.flush()
    return seats, earliest_exp


def mark_booking_seats_booked(db: Session, booking_id: str, show_id: str, seat_codes: List[str], user_id: str | None = None) -> None:
    now = utc_now()
    stmt = (
        select(ShowSeatState)
        .join(Seat, Seat.id == ShowSeatState.seat_id)
        .where(
            ShowSeatState.show_id == show_id,
            Seat.seat_code.in_(seat_codes),
        )
        .with_for_update()
    )
    states = list(db.execute(stmt).scalars().all())
    for st in states:
        exp = _aware(st.lock_expires_at)
        if st.status == "booked" and st.booking_id != booking_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Seat conflict detected while confirming booking.")
        if st.status == "locked" and exp and exp >= now and user_id and st.locked_by_user_id != user_id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Seat was locked by another customer after your hold expired.")
        st.status = "booked"
        st.booking_id = booking_id
        st.lock_expires_at = None
    db.flush()


def release_booking_seats(db: Session, booking_id: str) -> None:
    states = db.query(ShowSeatState).filter(ShowSeatState.booking_id == booking_id).all()
    for st in states:
        st.status = "available"
        st.locked_by_user_id = None
        st.lock_token = None
        st.lock_expires_at = None
        st.booking_id = None
    db.flush()
