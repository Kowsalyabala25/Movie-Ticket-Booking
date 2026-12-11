from datetime import datetime
from decimal import Decimal
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.database import Base
from app.core.security import utc_now
from app.models.user import gen_uuid


class Coupon(Base):
    __tablename__ = "coupons"
    __table_args__ = (
        UniqueConstraint("theatre_id", "code", name="uq_coupon_theatre_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    discount_type: Mapped[str] = mapped_column(String(16), nullable=False, default="percentage")  # percentage | flat
    discount_value: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    max_discount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    usage_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    used_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    theatre = relationship("Theatre", back_populates="coupons")


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("booking_code", name="uq_bookings_booking_code"),
        UniqueConstraint("invoice_number", name="uq_bookings_invoice_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    booking_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    show_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # pending_payment | confirmed | cancelled | refunded | expired
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending_payment", index=True)
    seat_codes: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    seat_snapshot: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    base_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    convenience_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    ticket_gst_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    fee_gst_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    gst_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    discount_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)

    coupon_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("coupons.id", ondelete="SET NULL"), nullable=True)
    coupon_code: Mapped[str | None] = mapped_column(String(40), nullable=True)

    invoice_number: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    qr_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    qr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    qr_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    qr_used_by_staff_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    lock_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancellation_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    user = relationship("User", foreign_keys=[user_id], back_populates="bookings")
    show = relationship("Show", back_populates="bookings")
    theatre = relationship("Theatre")
    payments = relationship("Payment", back_populates="booking", cascade="all, delete-orphan")
    refunds = relationship("Refund", back_populates="booking", cascade="all, delete-orphan")


class ShowSeatState(Base):
    __tablename__ = "show_seat_states"
    __table_args__ = (
        UniqueConstraint("show_id", "seat_id", name="uq_show_seat"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    show_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("shows.id", ondelete="CASCADE"), nullable=False, index=True
    )
    seat_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("seats.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # available | locked | booked
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="available", index=True)
    locked_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    lock_token: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    lock_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    booking_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True
    )

    show = relationship("Show", back_populates="seat_states")
    seat = relationship("Seat")


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_payment_idempotency_key"),
        UniqueConstraint("razorpay_order_id", name="uq_payment_razorpay_order"),
        UniqueConstraint("razorpay_payment_id", name="uq_payment_razorpay_payment"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    booking_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(100), nullable=False)
    razorpay_order_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    razorpay_payment_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    method: Mapped[str | None] = mapped_column(String(40), nullable=True)  # upi | card | netbanking | wallet
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    # created | authorized | captured | failed | refunded | partially_refunded
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="created", index=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    booking = relationship("Booking", back_populates="payments")


class Refund(Base):
    __tablename__ = "refunds"
    __table_args__ = (
        UniqueConstraint("razorpay_refund_id", name="uq_refund_razorpay_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    booking_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bookings.id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    razorpay_refund_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    # pending | processed | failed
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    initiated_by_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    booking = relationship("Booking", back_populates="refunds")


class TicketScanLog(Base):
    __tablename__ = "ticket_scan_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=gen_uuid)
    theatre_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("theatres.id", ondelete="CASCADE"), nullable=False, index=True
    )
    booking_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("bookings.id", ondelete="SET NULL"), nullable=True, index=True
    )
    scanned_by_staff_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    qr_code_raw: Mapped[str] = mapped_column(Text, nullable=False)
    scan_result: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
