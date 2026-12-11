import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_permission, require_roles, resolve_admin_theatre_id
from app.core.database import get_db
from app.core.security import hash_password, utc_now
from app.models import (
    Booking,
    Coupon,
    Movie,
    Payment,
    Refund,
    Screen,
    Seat,
    Show,
    ShowSeatState,
    Theatre,
    User,
)
from app.schemas.auth import UserOut
from app.schemas.booking import CouponCreate, CouponOut
from app.schemas.theatre import (
    MovieCreate,
    MovieOut,
    MovieUpdate,
    ScreenCreate,
    ScreenLayoutUpdate,
    ScreenOut,
    ShowCreate,
    ShowOut,
    ShowUpdate,
    StaffCreate,
    StaffUpdate,
    TheatreCreate,
    TheatreOut,
    TheatreUpdate,
)
from app.services.seat_lock_service import initialize_show_seat_states

router = APIRouter(tags=["Theatre Admin & Platform"])


def _slugify(value: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", value.lower().strip()).strip("-")
    return s or "item"


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


# ---------------- PLATFORM SUPER-ADMIN ----------------

@router.get("/platform/theatres", response_model=List[TheatreOut])
def list_all_theatres(
    _user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    return db.query(Theatre).order_by(Theatre.created_at.desc()).all()


@router.post("/platform/theatres", response_model=TheatreOut, status_code=status.HTTP_201_CREATED)
def onboard_theatre(
    payload: TheatreCreate,
    _user: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    if db.query(Theatre).filter(Theatre.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="Theatre slug already exists.")
    if payload.custom_domain and db.query(Theatre).filter(Theatre.custom_domain == payload.custom_domain).first():
        raise HTTPException(status_code=409, detail="Custom domain is already assigned to another theatre.")

    theatre = Theatre(
        name=payload.name.strip(),
        slug=payload.slug.strip(),
        custom_domain=payload.custom_domain.strip().lower() if payload.custom_domain else None,
        logo_url=payload.logo_url,
        banner_url=payload.banner_url,
        primary_color=payload.primary_color,
        accent_color=payload.accent_color,
        legal_name=payload.legal_name.strip(),
        gstin=payload.gstin.strip().upper() if payload.gstin else None,
        address=payload.address.strip(),
        city=payload.city.strip(),
        state=payload.state.strip(),
        pincode=payload.pincode.strip(),
        support_email=payload.support_email.lower().strip(),
        support_phone=payload.support_phone.strip(),
        support_hours=payload.support_hours.strip(),
        convenience_fee_type=payload.convenience_fee_type,
        convenience_fee_value=payload.convenience_fee_value,
        convenience_fee_gst_rate=payload.convenience_fee_gst_rate,
        ticket_gst_below_100_rate=payload.ticket_gst_below_100_rate,
        ticket_gst_above_100_rate=payload.ticket_gst_above_100_rate,
        cancellation_allowed=payload.cancellation_allowed,
        cancellation_cutoff_hours=payload.cancellation_cutoff_hours,
        refund_percentage_before_cutoff=payload.refund_percentage_before_cutoff,
        cancellation_policy_text=payload.cancellation_policy_text or Theatre.cancellation_policy_text.default.arg,
    )
    db.add(theatre)
    db.flush()

    if payload.admin_email and payload.admin_password:
        if db.query(User).filter(User.email == payload.admin_email.lower().strip()).first():
            db.rollback()
            raise HTTPException(status_code=409, detail="Admin email is already registered.")
        admin_user = User(
            full_name=(payload.admin_full_name or f"{theatre.name} Admin").strip(),
            email=payload.admin_email.lower().strip(),
            phone=theatre.support_phone,
            password_hash=hash_password(payload.admin_password),
            role="theatre_admin",
            theatre_id=theatre.id,
            permissions=[
                "manage_movies",
                "manage_shows",
                "manage_screens",
                "manage_bookings",
                "manage_refunds",
                "scan_tickets",
                "manage_staff",
                "manage_coupons",
                "manage_settings",
            ],
            is_email_verified=True,
            is_phone_verified=True,
        )
        db.add(admin_user)

    db.commit()
    db.refresh(theatre)
    return theatre


# ---------------- THEATRE ADMIN DASHBOARD & SETTINGS ----------------

@router.get("/admin/dashboard")
def admin_dashboard(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_roles("theatre_admin", "staff", "super_admin")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    now = utc_now()

    confirmed_bookings = db.query(Booking).filter(Booking.theatre_id == theatre_id, Booking.status == "confirmed").all()
    total_revenue = sum(Decimal(str(b.total_amount)) for b in confirmed_bookings)
    total_gst = sum(Decimal(str(b.gst_amount)) for b in confirmed_bookings)
    tickets_sold = sum(len(b.seat_codes or []) for b in confirmed_bookings)

    active_movies = db.query(Movie).filter(Movie.theatre_id == theatre_id, Movie.status == "running", Movie.is_active.is_(True)).count()
    upcoming_shows_rows = (
        db.query(Show, Movie, Screen)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .filter(Show.theatre_id == theatre_id, Show.status == "scheduled", Show.start_time >= now)
        .order_by(Show.start_time.asc())
        .limit(10)
        .all()
    )

    upcoming_shows = []
    for show, movie, screen in upcoming_shows_rows:
        booked_count = (
            db.query(ShowSeatState)
            .filter(ShowSeatState.show_id == show.id, ShowSeatState.status == "booked")
            .count()
        )
        upcoming_shows.append({
            "id": show.id,
            "movie_title": movie.title,
            "screen_name": screen.name,
            "start_time": show.start_time,
            "format": show.format,
            "language": show.language,
            "booked_seats": booked_count,
            "total_seats": screen.total_seats,
        })

    recent_rows = (
        db.query(Booking, User, Show, Movie)
        .join(User, User.id == Booking.user_id)
        .join(Show, Show.id == Booking.show_id)
        .join(Movie, Movie.id == Show.movie_id)
        .filter(Booking.theatre_id == theatre_id)
        .order_by(Booking.created_at.desc())
        .limit(10)
        .all()
    )
    recent_bookings = [
        {
            "id": b.id,
            "booking_code": b.booking_code,
            "customer_name": cust.full_name,
            "customer_email": cust.email,
            "movie_title": mv.title,
            "seat_codes": b.seat_codes,
            "total_amount": float(b.total_amount),
            "status": b.status,
            "created_at": b.created_at,
        }
        for b, cust, _sh, mv in recent_rows
    ]

    return {
        "kpis": {
            "confirmed_bookings": len(confirmed_bookings),
            "tickets_sold": tickets_sold,
            "total_revenue": float(total_revenue),
            "total_gst_collected": float(total_gst),
            "active_movies": active_movies,
            "upcoming_shows_count": len(upcoming_shows),
        },
        "upcoming_shows": upcoming_shows,
        "recent_bookings": recent_bookings,
    }


@router.get("/admin/theatre", response_model=TheatreOut)
def get_admin_theatre(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_roles("theatre_admin", "staff", "super_admin")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    theatre = db.query(Theatre).filter(Theatre.id == theatre_id).first()
    if not theatre:
        raise HTTPException(status_code=404, detail="Theatre not found.")
    return theatre


@router.put("/admin/theatre", response_model=TheatreOut)
def update_admin_theatre(
    payload: TheatreUpdate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_settings")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    theatre = db.query(Theatre).filter(Theatre.id == theatre_id).first()
    if not theatre:
        raise HTTPException(status_code=404, detail="Theatre not found.")

    data = payload.model_dump(exclude_unset=True)
    if "custom_domain" in data and data["custom_domain"]:
        domain = data["custom_domain"].strip().lower()
        conflict = db.query(Theatre).filter(Theatre.custom_domain == domain, Theatre.id != theatre.id).first()
        if conflict:
            raise HTTPException(status_code=409, detail="Custom domain is already in use.")
        data["custom_domain"] = domain

    for field, value in data.items():
        setattr(theatre, field, value)
    db.commit()
    db.refresh(theatre)
    return theatre


# ---------------- SCREENS & SEATING LAYOUT ----------------

@router.get("/admin/screens", response_model=List[ScreenOut])
def list_screens(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_roles("theatre_admin", "staff", "super_admin")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    return db.query(Screen).filter(Screen.theatre_id == theatre_id).order_by(Screen.name.asc()).all()


def _replace_screen_seats(db: Session, screen: Screen, seats_in: list) -> None:
    db.query(Seat).filter(Seat.screen_id == screen.id).delete()
    db.flush()

    rows = set()
    max_col = 0
    active_count = 0
    new_seats = []
    for item in seats_in:
        rows.add(item.row_label)
        if item.col_number > max_col:
            max_col = item.col_number
        if item.is_active and not item.is_aisle:
            active_count += 1
        new_seats.append(
            Seat(
                screen_id=screen.id,
                row_label=item.row_label.upper().strip(),
                col_number=item.col_number,
                seat_code=item.seat_code.upper().strip(),
                category=item.category,
                default_price=item.default_price,
                is_aisle=item.is_aisle,
                is_active=item.is_active,
            )
        )
    db.add_all(new_seats)
    screen.total_rows = len(rows)
    screen.total_cols = max_col
    screen.total_seats = active_count


@router.post("/admin/screens", response_model=ScreenOut, status_code=status.HTTP_201_CREATED)
def create_screen(
    payload: ScreenCreate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_screens")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    if db.query(Screen).filter(Screen.theatre_id == theatre_id, Screen.name == payload.name.strip()).first():
        raise HTTPException(status_code=409, detail="Screen with this name already exists in this theatre.")

    screen = Screen(
        theatre_id=theatre_id,
        name=payload.name.strip(),
        screen_type=payload.screen_type.strip(),
    )
    db.add(screen)
    db.flush()

    if payload.seats:
        _replace_screen_seats(db, screen, payload.seats)

    db.commit()
    db.refresh(screen)
    return screen


@router.put("/admin/screens/{screen_id}", response_model=ScreenOut)
def update_screen(
    screen_id: str,
    payload: ScreenLayoutUpdate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_screens")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    screen = db.query(Screen).filter(Screen.id == screen_id, Screen.theatre_id == theatre_id).first()
    if not screen:
        raise HTTPException(status_code=404, detail="Screen not found.")

    if payload.name is not None:
        screen.name = payload.name.strip()
    if payload.screen_type is not None:
        screen.screen_type = payload.screen_type.strip()
    if payload.is_active is not None:
        screen.is_active = payload.is_active
    if payload.seats is not None:
        # Block layout replacement if future scheduled shows already have bookings on this screen
        has_active_bookings = (
            db.query(Booking)
            .join(Show, Show.id == Booking.show_id)
            .filter(Show.screen_id == screen.id, Show.status == "scheduled", Booking.status.in_(["confirmed", "pending_payment"]))
            .first()
        )
        if has_active_bookings:
            raise HTTPException(
                status_code=409,
                detail="Cannot overwrite seating layout while active bookings exist on scheduled shows for this screen.",
            )
        _replace_screen_seats(db, screen, payload.seats)

    db.commit()
    db.refresh(screen)
    return screen


# ---------------- MOVIES ----------------

@router.get("/admin/movies", response_model=List[MovieOut])
def admin_list_movies(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_roles("theatre_admin", "staff", "super_admin")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    return db.query(Movie).filter(Movie.theatre_id == theatre_id).order_by(Movie.created_at.desc()).all()


@router.post("/admin/movies", response_model=MovieOut, status_code=status.HTTP_201_CREATED)
def create_movie(
    payload: MovieCreate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_movies")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    slug = payload.slug.strip() if payload.slug else _slugify(payload.title)
    if db.query(Movie).filter(Movie.theatre_id == theatre_id, Movie.slug == slug).first():
        slug = f"{slug}-{utc_now().strftime('%H%M%S')}"

    movie = Movie(
        theatre_id=theatre_id,
        title=payload.title.strip(),
        slug=slug,
        description=payload.description.strip(),
        poster_url=payload.poster_url.strip(),
        banner_url=payload.banner_url.strip() if payload.banner_url else None,
        trailer_url=payload.trailer_url.strip() if payload.trailer_url else None,
        duration_minutes=payload.duration_minutes,
        language=payload.language.strip(),
        genres=payload.genres,
        certificate=payload.certificate.strip(),
        release_date=payload.release_date,
        cast_crew=payload.cast_crew,
        status=payload.status,
    )
    db.add(movie)
    db.commit()
    db.refresh(movie)
    return movie


@router.put("/admin/movies/{movie_id}", response_model=MovieOut)
def update_movie(
    movie_id: str,
    payload: MovieUpdate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_movies")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    movie = db.query(Movie).filter(Movie.id == movie_id, Movie.theatre_id == theatre_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(movie, field, value)
    db.commit()
    db.refresh(movie)
    return movie


@router.delete("/admin/movies/{movie_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_movie(
    movie_id: str,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_movies")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    movie = db.query(Movie).filter(Movie.id == movie_id, Movie.theatre_id == theatre_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found.")
    has_bookings = (
        db.query(Booking)
        .join(Show, Show.id == Booking.show_id)
        .filter(Show.movie_id == movie.id, Booking.status == "confirmed")
        .first()
    )
    if has_bookings:
        movie.status = "archived"
        movie.is_active = False
        db.commit()
        return
    db.delete(movie)
    db.commit()


# ---------------- SHOWS ----------------

@router.get("/admin/shows")
def admin_list_shows(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_roles("theatre_admin", "staff", "super_admin")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    rows = (
        db.query(Show, Movie, Screen)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .filter(Show.theatre_id == theatre_id)
        .order_by(Show.start_time.desc())
        .all()
    )
    return [
        {
            **ShowOut.model_validate(show).model_dump(),
            "movie_title": movie.title,
            "screen_name": screen.name,
            "total_seats": screen.total_seats,
            "booked_seats": db.query(ShowSeatState)
            .filter(ShowSeatState.show_id == show.id, ShowSeatState.status == "booked")
            .count(),
        }
        for show, movie, screen in rows
    ]


@router.post("/admin/shows", response_model=ShowOut, status_code=status.HTTP_201_CREATED)
def create_show(
    payload: ShowCreate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_shows")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    screen = db.query(Screen).filter(Screen.id == payload.screen_id, Screen.theatre_id == theatre_id).first()
    if not screen:
        raise HTTPException(status_code=404, detail="Screen not found in this theatre.")
    if screen.total_seats == 0:
        raise HTTPException(status_code=400, detail="Configure seats for this screen before scheduling shows.")

    movie = db.query(Movie).filter(Movie.id == payload.movie_id, Movie.theatre_id == theatre_id).first()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found in this theatre.")

    start_dt = _aware(payload.start_time)
    end_dt = start_dt + timedelta(minutes=movie.duration_minutes + 20)  # 20 mins cleaning/ad buffer

    # Prevent overlapping shows on same screen
    existing_shows = db.query(Show).filter(Show.screen_id == screen.id, Show.status == "scheduled").all()
    for ex in existing_shows:
        ex_start = _aware(ex.start_time)
        ex_end = _aware(ex.end_time)
        if start_dt < ex_end and end_dt > ex_start:
            raise HTTPException(
                status_code=409,
                detail=f"Schedule conflict with existing show on {screen.name} ({ex_start.isoformat()}).",
            )

    show = Show(
        theatre_id=theatre_id,
        screen_id=screen.id,
        movie_id=movie.id,
        show_date=start_dt.date(),
        start_time=start_dt,
        end_time=end_dt,
        language=(payload.language or movie.language).strip(),
        format=payload.format.strip(),
        category_prices=payload.category_prices,
        status="scheduled",
    )
    db.add(show)
    db.flush()
    initialize_show_seat_states(db, show)
    db.commit()
    db.refresh(show)
    return show


@router.put("/admin/shows/{show_id}", response_model=ShowOut)
def update_show(
    show_id: str,
    payload: ShowUpdate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_shows")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    show = db.query(Show).filter(Show.id == show_id, Show.theatre_id == theatre_id).first()
    if not show:
        raise HTTPException(status_code=404, detail="Show not found.")
    data = payload.model_dump(exclude_unset=True)
    if "start_time" in data and data["start_time"]:
        movie = db.query(Movie).filter(Movie.id == show.movie_id).first()
        st = _aware(data["start_time"])
        new_end = st + timedelta(minutes=(movie.duration_minutes if movie else 120) + 20)
        other_shows = db.query(Show).filter(Show.screen_id == show.screen_id, Show.id != show.id, Show.status == "scheduled").all()
        for ex in other_shows:
            ex_start = _aware(ex.start_time)
            ex_end = _aware(ex.end_time)
            if st < ex_end and new_end > ex_start:
                raise HTTPException(
                    status_code=409,
                    detail=f"Schedule conflict with existing show ({ex_start.isoformat()}).",
                )
        show.start_time = st
        show.show_date = st.date()
        show.end_time = new_end
        del data["start_time"]
    for k, v in data.items():
        setattr(show, k, v)
    db.commit()
    db.refresh(show)
    return show


# ---------------- COUPONS ----------------

@router.get("/admin/coupons", response_model=List[CouponOut])
def list_coupons(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_coupons")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    return db.query(Coupon).filter(Coupon.theatre_id == theatre_id).order_by(Coupon.created_at.desc()).all()


@router.post("/admin/coupons", response_model=CouponOut, status_code=status.HTTP_201_CREATED)
def create_coupon(
    payload: CouponCreate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_coupons")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    if _aware(payload.valid_until) <= _aware(payload.valid_from):
        raise HTTPException(status_code=400, detail="Coupon valid_until must be after valid_from.")
    code = payload.code.strip().upper()
    if db.query(Coupon).filter(Coupon.theatre_id == theatre_id, Coupon.code == code).first():
        raise HTTPException(status_code=409, detail="Coupon code already exists for this theatre.")
    coupon = Coupon(
        theatre_id=theatre_id,
        code=code,
        description=payload.description.strip(),
        discount_type=payload.discount_type,
        discount_value=payload.discount_value,
        max_discount=payload.max_discount,
        min_order_amount=payload.min_order_amount,
        valid_from=payload.valid_from,
        valid_until=payload.valid_until,
        usage_limit=payload.usage_limit,
    )
    db.add(coupon)
    db.commit()
    db.refresh(coupon)
    return coupon


@router.patch("/admin/coupons/{coupon_id}/toggle", response_model=CouponOut)
def toggle_coupon(
    coupon_id: str,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_coupons")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    coupon = db.query(Coupon).filter(Coupon.id == coupon_id, Coupon.theatre_id == theatre_id).first()
    if not coupon:
        raise HTTPException(status_code=404, detail="Coupon not found.")
    coupon.is_active = not coupon.is_active
    db.commit()
    db.refresh(coupon)
    return coupon


# ---------------- BOOKINGS & CUSTOMERS ----------------

@router.get("/admin/bookings")
def admin_list_bookings(
    status_filter: Optional[str] = None,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_bookings")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    query = (
        db.query(Booking, User, Show, Movie, Screen)
        .join(User, User.id == Booking.user_id)
        .join(Show, Show.id == Booking.show_id)
        .join(Movie, Movie.id == Show.movie_id)
        .join(Screen, Screen.id == Show.screen_id)
        .filter(Booking.theatre_id == theatre_id)
    )
    if status_filter:
        query = query.filter(Booking.status == status_filter)
    rows = query.order_by(Booking.created_at.desc()).limit(200).all()

    results = []
    for b, cust, sh, mv, scr in rows:
        pay = db.query(Payment).filter(Payment.booking_id == b.id).order_by(Payment.created_at.desc()).first()
        ref = db.query(Refund).filter(Refund.booking_id == b.id).order_by(Refund.created_at.desc()).first()
        results.append({
            "id": b.id,
            "booking_code": b.booking_code,
            "invoice_number": b.invoice_number,
            "status": b.status,
            "customer_name": cust.full_name,
            "customer_email": cust.email,
            "customer_phone": cust.phone,
            "movie_title": mv.title,
            "screen_name": scr.name,
            "show_time": sh.start_time,
            "seat_codes": b.seat_codes,
            "base_amount": float(b.base_amount),
            "convenience_fee": float(b.convenience_fee),
            "gst_amount": float(b.gst_amount),
            "discount_amount": float(b.discount_amount),
            "total_amount": float(b.total_amount),
            "qr_used": b.qr_used,
            "qr_used_at": b.qr_used_at,
            "payment_status": pay.status if pay else None,
            "payment_method": pay.method if pay else None,
            "razorpay_payment_id": pay.razorpay_payment_id if pay else None,
            "refund_amount": float(ref.amount) if ref else None,
            "refund_status": ref.status if ref else None,
            "created_at": b.created_at,
        })
    return results


# ---------------- STAFF MANAGEMENT ----------------

@router.get("/admin/staff", response_model=List[UserOut])
def list_staff(
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_staff")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    return (
        db.query(User)
        .filter(User.theatre_id == theatre_id, User.role.in_(["staff", "theatre_admin"]))
        .order_by(User.created_at.desc())
        .all()
    )


@router.post("/admin/staff", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_staff(
    payload: StaffCreate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_staff")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=409, detail="Email is already registered.")

    staff = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        theatre_id=theatre_id,
        permissions=payload.permissions,
        is_email_verified=True,
        is_phone_verified=bool(payload.phone),
    )
    db.add(staff)
    db.commit()
    db.refresh(staff)
    return staff


@router.patch("/admin/staff/{staff_id}", response_model=UserOut)
def update_staff(
    staff_id: str,
    payload: StaffUpdate,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
    user: User = Depends(require_permission("manage_staff")),
    db: Session = Depends(get_db),
):
    theatre_id = resolve_admin_theatre_id(user, x_theatre_id)
    staff = db.query(User).filter(User.id == staff_id, User.theatre_id == theatre_id).first()
    if not staff:
        raise HTTPException(status_code=404, detail="Staff member not found.")
    if staff.id == user.id:
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail="You cannot suspend your own account.")
        if payload.role and payload.role != user.role:
            raise HTTPException(status_code=400, detail="You cannot demote your own role.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(staff, field, value)
    db.commit()
    db.refresh(staff)
    return staff
