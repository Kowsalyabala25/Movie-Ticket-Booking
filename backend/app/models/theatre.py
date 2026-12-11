from datetime import datetime
from decimal import Decimal
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.core.security import utc_now
from app.models.user import gen_uuid


class Theatre(Base):
    __tablename__ = "theatres"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_theatres_slug"),
        UniqueConstraint("custom_domain", name="uq_theatres_custom_domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    custom_domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    banner_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    primary_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#e11d48")
    accent_color: Mapped[str] = mapped_column(String(16), nullable=False, default="#f59e0b")

    # Legal & GST Compliance (India)
    legal_name: Mapped[str] = mapped_column(String(200), nullable=False)
    gstin: Mapped[str | None] = mapped_column(String(20), nullable=True)
    address: Mapped[str] = mapped_column(String(400), nullable=False)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    pincode: Mapped[str] = mapped_column(String(12), nullable=False)

    # Customer Support Info
    support_email: Mapped[str] = mapped_column(String(255), nullable=False)
    support_phone: Mapped[str] = mapped_column(String(25), nullable=False)
    support_hours: Mapped[str] = mapped_column(String(120), nullable=False, default="10:00 AM - 11:00 PM IST")

    # Pricing, Convenience Fees & Indian GST Config
    convenience_fee_type: Mapped[str] = mapped_column(String(16), nullable=False, default="percentage")  # fixed | percentage
    convenience_fee_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("10.00"))
    convenience_fee_gst_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("18.00"))
    ticket_gst_below_100_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("12.00"))
    ticket_gst_above_100_rate: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("18.00"))

    # Cancellation & Refund Policy
    cancellation_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    cancellation_cutoff_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    refund_percentage_before_cutoff: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False, default=Decimal("85.00"))
    cancellation_policy_text: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        default="Cancellations are permitted up to 2 hours before showtime. 85% of ticket base value and applicable taxes are refunded to original payment method within 5-7 business days. Convenience fees are non-refundable.",
    )

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    staff_members = relationship("User", back_populates="theatre")
    screens = relationship("Screen", back_populates="theatre", cascade="all, delete-orphan")
    movies = relationship("Movie", back_populates="theatre", cascade="all, delete-orphan")
    shows = relationship("Show", back_populates="theatre", cascade="all, delete-orphan")
    coupons = relationship("Coupon", back_populates="theatre", cascade="all, delete-orphan")


class Screen(Base):
    __tablename__ = "screens"
    __table_args__ = (
        UniqueConstraint("theatre_id", "name", name="uq_screen_theatre_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    screen_type: Mapped[str] = mapped_column(String(40), nullable=False, default="2D")
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_cols: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    theatre = relationship("Theatre", back_populates="screens")
    seats = relationship("Seat", back_populates="screen", cascade="all, delete-orphan")
    shows = relationship("Show", back_populates="screen", cascade="all, delete-orphan")


class Seat(Base):
    __tablename__ = "seats"
    __table_args__ = (
        UniqueConstraint("screen_id", "row_label", "col_number", name="uq_seat_screen_row_col"),
        UniqueConstraint("screen_id", "seat_code", name="uq_seat_screen_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    screen_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("screens.id", ondelete="CASCADE"), nullable=False, index=True
    )
    row_label: Mapped[str] = mapped_column(String(8), nullable=False)
    col_number: Mapped[int] = mapped_column(Integer, nullable=False)
    seat_code: Mapped[str] = mapped_column(String(16), nullable=False)
    # regular | premium | recliner | vip
    category: Mapped[str] = mapped_column(String(24), nullable=False, default="regular")
    default_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("180.00"))
    is_aisle: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    screen = relationship("Screen", back_populates="seats")
