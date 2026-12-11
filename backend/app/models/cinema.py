from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.core.security import utc_now
from app.models.user import gen_uuid


class Movie(Base):
    __tablename__ = "movies"
    __table_args__ = (
        UniqueConstraint("theatre_id", "slug", name="uq_movie_theatre_slug"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(220), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    poster_url: Mapped[str] = mapped_column(String(500), nullable=False)
    banner_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    trailer_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    language: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    genres: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    certificate: Mapped[str] = mapped_column(String(16), nullable=False, default="UA")
    release_date: Mapped[date] = mapped_column(Date, nullable=False)
    cast_crew: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    # running | upcoming | archived
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="running", index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    theatre = relationship("Theatre", back_populates="movies")
    shows = relationship("Show", back_populates="movie", cascade="all, delete-orphan")


class Show(Base):
    __tablename__ = "shows"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    screen_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("screens.id", ondelete="CASCADE"), nullable=False, index=True
    )
    movie_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("movies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    show_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    language: Mapped[str] = mapped_column(String(60), nullable=False)
    format: Mapped[str] = mapped_column(String(32), nullable=False, default="2D")
    # {"regular": 180.0, "premium": 260.0, "recliner": 450.0, "vip": 600.0}
    category_prices: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    # scheduled | cancelled | completed
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    theatre = relationship("Theatre", back_populates="shows")
    screen = relationship("Screen", back_populates="shows")
    movie = relationship("Movie", back_populates="shows")
    seat_states = relationship("ShowSeatState", back_populates="show", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="show")
