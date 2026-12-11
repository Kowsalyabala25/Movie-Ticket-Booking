from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, resolve_tenant_from_request
from app.core.database import get_db
from app.core.security import utc_now
from app.models import Movie, Screen, Seat, Show, ShowSeatState, Theatre, User
from app.schemas.theatre import MovieOut, TheatreOut
from app.services.pricing_service import resolve_seat_price
from app.services.seat_lock_service import initialize_show_seat_states, release_expired_locks

router = APIRouter(prefix="/public", tags=["Public Cinema Discovery"])


@router.get("/theatres", response_model=List[TheatreOut])
def list_theatres(
    city: Optional[str] = None,
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Theatre).filter(Theatre.is_active.is_(True))
    if city:
        query = query.filter(Theatre.city.ilike(f"%{city.strip()}%"))
    if q:
        query = query.filter(Theatre.name.ilike(f"%{q.strip()}%"))
    return query.order_by(Theatre.name.asc()).all()


@router.get("/theatres/resolve", response_model=Optional[TheatreOut])
def resolve_theatre(
    request: Request,
    slug: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return resolve_tenant_from_request(request, db, theatre_slug=slug)


@router.get("/movies", response_model=List[MovieOut])
def list_movies(
    request: Request,
    theatre_slug: Optional[str] = None,
    theatre_id: Optional[str] = None,
    city: Optional[str] = None,
    language: Optional[str] = None,
    genre: Optional[str] = None,
    status: Optional[str] = Query(default=None, pattern="^(running|upcoming)$"),
    q: Optional[str] = None,
    db: Session = Depends(get_db),
):
    query = db.query(Movie).join(Theatre, Theatre.id == Movie.theatre_id).filter(
        Movie.is_active.is_(True),
        Theatre.is_active.is_(True),
        Movie.status != "archived",
    )

    tenant = resolve_tenant_from_request(request, db, theatre_slug=theatre_slug)
    if tenant:
        query = query.filter(Movie.theatre_id == tenant.id)
    elif theatre_id:
        query = query.filter(Movie.theatre_id == theatre_id)

    if city:
        query = query.filter(Theatre.city.ilike(f"%{city.strip()}%"))
    if language:
        query = query.filter(Movie.language.ilike(f"%{language.strip()}%"))
    if status:
        query = query.filter(Movie.status == status)
    if q:
        search = f"%{q.strip()}%"
        query = query.filter(Movie.title.ilike(search) | Movie.description.ilike(search))

    movies = query.order_by(Movie.release_date.desc()).all()
    if genre:
        g_lower = genre.strip().lower()
        movies = [m for m in movies if any(g.lower() == g_lower for g in (m.genres or []))]
    return movies


@router.get("/movies/{movie_id}")
def get_movie_detail(movie_id: str, db: Session = Depends(get_db)):
    movie = db.query(Movie).filter(Movie.id == movie_id, Movie.is_active.is_(True)).first()
    if not movie:
        raise HTTPException(status_code=404, detail="Movie not found.")
    theatre = db.query(Theatre).filter(Theatre.id == movie.theatre_id).first()
    return {
        "movie": MovieOut.model_validate(movie),
        "theatre": TheatreOut.model_validate(theatre) if theatre else None,
    }


@router.get("/shows")
def list_shows(
    request: Request,
    movie_id: Optional[str] = None,
    theatre_id: Optional[str] = None,
    theatre_slug: Optional[str] = None,
    show_date: Optional[date] = None,
    db: Session = Depends(get_db),
):
    query = (
        db.query(Show, Screen, Theatre, Movie)
        .join(Screen, Screen.id == Show.screen_id)
        .join(Theatre, Theatre.id == Show.theatre_id)
        .join(Movie, Movie.id == Show.movie_id)
        .filter(
            Show.status == "scheduled",
            Theatre.is_active.is_(True),
            Screen.is_active.is_(True),
            Movie.is_active.is_(True),
            Movie.status != "archived",
        )
    )

    tenant = resolve_tenant_from_request(request, db, theatre_slug=theatre_slug)
    if tenant:
        query = query.filter(Show.theatre_id == tenant.id)
    elif theatre_id:
        query = query.filter(Show.theatre_id == theatre_id)

    if movie_id:
        query = query.filter(Show.movie_id == movie_id)
    if show_date:
        query = query.filter(Show.show_date == show_date)

    rows = query.order_by(Show.start_time.asc()).all()
    now = utc_now()
    results = []
    for show, screen, theatre, movie in rows:
        total_seats = screen.total_seats
        booked_or_locked = (
            db.query(ShowSeatState)
            .filter(
                ShowSeatState.show_id == show.id,
                or_(
                    ShowSeatState.status == "booked",
                    and_(ShowSeatState.status == "locked", ShowSeatState.lock_expires_at >= now),
                ),
            )
            .count()
        )
        results.append({
            "id": show.id,
            "theatre_id": theatre.id,
            "theatre_name": theatre.name,
            "theatre_slug": theatre.slug,
            "theatre_city": theatre.city,
            "screen_id": screen.id,
            "screen_name": screen.name,
            "screen_type": screen.screen_type,
            "movie_id": movie.id,
            "movie_title": movie.title,
            "poster_url": movie.poster_url,
            "show_date": show.show_date,
            "start_time": show.start_time,
            "end_time": show.end_time,
            "language": show.language,
            "format": show.format,
            "category_prices": show.category_prices,
            "available_seats": max(0, total_seats - booked_or_locked),
            "total_seats": total_seats,
        })
    return results


@router.get("/shows/{show_id}/seats")
def get_show_seat_map(
    show_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    show = db.query(Show).filter(Show.id == show_id).first()
    if not show:
        raise HTTPException(status_code=404, detail="Show not found.")
    if show.status != "scheduled":
        raise HTTPException(status_code=400, detail=f"Bookings are closed because this show is {show.status}.")

    screen = db.query(Screen).filter(Screen.id == show.screen_id).first()
    theatre = db.query(Theatre).filter(Theatre.id == show.theatre_id).first()
    movie = db.query(Movie).filter(Movie.id == show.movie_id).first()

    initialize_show_seat_states(db, show)
    release_expired_locks(db, show.id)
    db.commit()

    seats = (
        db.query(Seat)
        .filter(Seat.screen_id == screen.id, Seat.is_active.is_(True))
        .order_by(Seat.row_label.asc(), Seat.col_number.asc())
        .all()
    )
    states = {
        st.seat_id: st
        for st in db.query(ShowSeatState).filter(ShowSeatState.show_id == show.id).all()
    }

    seat_items = []
    categories_summary = {}
    for s in seats:
        st = states.get(s.id)
        price = float(resolve_seat_price(s, show))
        if not s.is_aisle:
            categories_summary[s.category] = price
        seat_status = "aisle" if s.is_aisle else (st.status if st else "available")
        locked_by_me = bool(user and st and st.status == "locked" and st.locked_by_user_id == user.id)
        seat_items.append({
            "id": s.id,
            "row_label": s.row_label,
            "col_number": s.col_number,
            "seat_code": s.seat_code,
            "category": s.category,
            "price": price,
            "is_aisle": s.is_aisle,
            "status": seat_status,
            "locked_by_me": locked_by_me,
            "lock_expires_at": st.lock_expires_at if (st and st.status == "locked") else None,
        })

    return {
        "show": {
            "id": show.id,
            "show_date": show.show_date,
            "start_time": show.start_time,
            "end_time": show.end_time,
            "language": show.language,
            "format": show.format,
            "status": show.status,
        },
        "movie": MovieOut.model_validate(movie) if movie else None,
        "theatre": TheatreOut.model_validate(theatre) if theatre else None,
        "screen": {
            "id": screen.id,
            "name": screen.name,
            "screen_type": screen.screen_type,
            "total_rows": screen.total_rows,
            "total_cols": screen.total_cols,
        },
        "categories": categories_summary,
        "seats": seat_items,
    }
