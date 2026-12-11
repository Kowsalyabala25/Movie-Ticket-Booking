from datetime import date, datetime
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class TheatreCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(min_length=2, max_length=100, pattern="^[a-z0-9-]+$")
    custom_domain: Optional[str] = Field(default=None, max_length=255)
    logo_url: Optional[str] = Field(default=None, max_length=500)
    banner_url: Optional[str] = Field(default=None, max_length=500)
    primary_color: str = Field(default="#e11d48", max_length=16)
    accent_color: str = Field(default="#f59e0b", max_length=16)

    legal_name: str = Field(min_length=2, max_length=200)
    gstin: Optional[str] = Field(default=None, max_length=20)
    address: str = Field(min_length=4, max_length=400)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    pincode: str = Field(min_length=4, max_length=12)

    support_email: EmailStr
    support_phone: str = Field(min_length=8, max_length=25)
    support_hours: str = Field(default="10:00 AM - 11:00 PM IST", max_length=120)

    convenience_fee_type: str = Field(default="percentage", pattern="^(fixed|percentage)$")
    convenience_fee_value: Decimal = Field(default=Decimal("10.00"), ge=0)
    convenience_fee_gst_rate: Decimal = Field(default=Decimal("18.00"), ge=0, le=28)
    ticket_gst_below_100_rate: Decimal = Field(default=Decimal("12.00"), ge=0, le=28)
    ticket_gst_above_100_rate: Decimal = Field(default=Decimal("18.00"), ge=0, le=28)

    cancellation_allowed: bool = True
    cancellation_cutoff_hours: int = Field(default=2, ge=0, le=72)
    refund_percentage_before_cutoff: Decimal = Field(default=Decimal("85.00"), ge=0, le=100)
    cancellation_policy_text: Optional[str] = None

    # Initial theatre admin user created during onboarding
    admin_full_name: Optional[str] = None
    admin_email: Optional[EmailStr] = None
    admin_password: Optional[str] = Field(default=None, min_length=8, max_length=128)


class TheatreUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    custom_domain: Optional[str] = None
    logo_url: Optional[str] = None
    banner_url: Optional[str] = None
    primary_color: Optional[str] = None
    accent_color: Optional[str] = None
    legal_name: Optional[str] = None
    gstin: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    support_email: Optional[EmailStr] = None
    support_phone: Optional[str] = None
    support_hours: Optional[str] = None
    convenience_fee_type: Optional[str] = Field(default=None, pattern="^(fixed|percentage)$")
    convenience_fee_value: Optional[Decimal] = Field(default=None, ge=0)
    convenience_fee_gst_rate: Optional[Decimal] = Field(default=None, ge=0, le=28)
    ticket_gst_below_100_rate: Optional[Decimal] = Field(default=None, ge=0, le=28)
    ticket_gst_above_100_rate: Optional[Decimal] = Field(default=None, ge=0, le=28)
    cancellation_allowed: Optional[bool] = None
    cancellation_cutoff_hours: Optional[int] = Field(default=None, ge=0, le=72)
    refund_percentage_before_cutoff: Optional[Decimal] = Field(default=None, ge=0, le=100)
    cancellation_policy_text: Optional[str] = None
    is_active: Optional[bool] = None


class TheatreOut(BaseModel):
    id: str
    name: str
    slug: str
    custom_domain: Optional[str] = None
    logo_url: Optional[str] = None
    banner_url: Optional[str] = None
    primary_color: str
    accent_color: str
    legal_name: str
    gstin: Optional[str] = None
    address: str
    city: str
    state: str
    pincode: str
    support_email: str
    support_phone: str
    support_hours: str
    convenience_fee_type: str
    convenience_fee_value: Decimal
    convenience_fee_gst_rate: Decimal
    ticket_gst_below_100_rate: Decimal
    ticket_gst_above_100_rate: Decimal
    cancellation_allowed: bool
    cancellation_cutoff_hours: int
    refund_percentage_before_cutoff: Decimal
    cancellation_policy_text: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class SeatItemIn(BaseModel):
    row_label: str = Field(min_length=1, max_length=8)
    col_number: int = Field(ge=1, le=50)
    seat_code: str = Field(min_length=1, max_length=16)
    category: str = Field(default="regular", pattern="^(regular|premium|recliner|vip)$")
    default_price: Decimal = Field(ge=0)
    is_aisle: bool = False
    is_active: bool = True


class ScreenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    screen_type: str = Field(default="2D", max_length=40)
    seats: List[SeatItemIn] = Field(default_factory=list)


class ScreenLayoutUpdate(BaseModel):
    name: Optional[str] = None
    screen_type: Optional[str] = None
    is_active: Optional[bool] = None
    seats: Optional[List[SeatItemIn]] = None


class SeatOut(BaseModel):
    id: str
    row_label: str
    col_number: int
    seat_code: str
    category: str
    default_price: Decimal
    is_aisle: bool
    is_active: bool

    model_config = {"from_attributes": True}


class ScreenOut(BaseModel):
    id: str
    theatre_id: str
    name: str
    screen_type: str
    total_rows: int
    total_cols: int
    total_seats: int
    is_active: bool
    seats: List[SeatOut] = []

    model_config = {"from_attributes": True}


class MovieCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    slug: Optional[str] = None
    description: str = Field(min_length=10)
    poster_url: str = Field(min_length=4, max_length=500)
    banner_url: Optional[str] = Field(default=None, max_length=500)
    trailer_url: Optional[str] = Field(default=None, max_length=500)
    duration_minutes: int = Field(ge=20, le=400)
    language: str = Field(min_length=2, max_length=60)
    genres: List[str] = Field(min_length=1)
    certificate: str = Field(default="UA", max_length=16)
    release_date: date
    cast_crew: List[Dict[str, str]] = Field(default_factory=list)
    status: str = Field(default="running", pattern="^(running|upcoming|archived)$")


class MovieUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    poster_url: Optional[str] = None
    banner_url: Optional[str] = None
    trailer_url: Optional[str] = None
    duration_minutes: Optional[int] = Field(default=None, ge=20, le=400)
    language: Optional[str] = None
    genres: Optional[List[str]] = None
    certificate: Optional[str] = None
    release_date: Optional[date] = None
    cast_crew: Optional[List[Dict[str, str]]] = None
    status: Optional[str] = Field(default=None, pattern="^(running|upcoming|archived)$")
    is_active: Optional[bool] = None


class MovieOut(BaseModel):
    id: str
    theatre_id: str
    title: str
    slug: str
    description: str
    poster_url: str
    banner_url: Optional[str] = None
    trailer_url: Optional[str] = None
    duration_minutes: int
    language: str
    genres: List[str]
    certificate: str
    release_date: date
    cast_crew: List[Dict[str, str]] = []
    status: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class ShowCreate(BaseModel):
    screen_id: str
    movie_id: str
    start_time: datetime
    language: Optional[str] = None
    format: str = Field(default="2D", max_length=32)
    category_prices: Dict[str, float] = Field(default_factory=dict)


class ShowUpdate(BaseModel):
    start_time: Optional[datetime] = None
    language: Optional[str] = None
    format: Optional[str] = None
    category_prices: Optional[Dict[str, float]] = None
    status: Optional[str] = Field(default=None, pattern="^(scheduled|cancelled|completed)$")


class ShowOut(BaseModel):
    id: str
    theatre_id: str
    screen_id: str
    movie_id: str
    show_date: date
    start_time: datetime
    end_time: datetime
    language: str
    format: str
    category_prices: Dict[str, float]
    status: str

    model_config = {"from_attributes": True}


class StaffCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(min_length=8, max_length=128)
    role: str = Field(default="staff", pattern="^(staff|theatre_admin)$")
    permissions: List[str] = Field(default_factory=lambda: ["scan_tickets"])


class StaffUpdate(BaseModel):
    full_name: Optional[str] = None
    phone: Optional[str] = None
    role: Optional[str] = Field(default=None, pattern="^(staff|theatre_admin)$")
    permissions: Optional[List[str]] = None
    is_active: Optional[bool] = None
