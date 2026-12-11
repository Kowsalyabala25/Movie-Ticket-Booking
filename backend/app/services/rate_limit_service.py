import threading
import time
from collections import defaultdict, deque
from datetime import timedelta, timezone
from fastapi import HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import utc_now
from app.models import OTPVerification

_ip_lock = threading.Lock()
_ip_buckets: dict[str, deque[float]] = defaultdict(deque)


def reset_rate_limits() -> None:
    with _ip_lock:
        _ip_buckets.clear()


def _client_ip(request: Request) -> str:
    xff = request.headers.get("x-forwarded-for")
    if xff:
        return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def enforce_ip_rate_limit(request: Request, bucket: str, limit_per_minute: int | None = None) -> None:
    settings = get_settings()
    limit = limit_per_minute if limit_per_minute is not None else settings.AUTH_RATE_LIMIT_PER_MINUTE
    if limit <= 0:
        return

    now_mono = time.monotonic()
    cutoff = now_mono - 60.0
    key = f"{bucket}:{_client_ip(request)}"

    with _ip_lock:
        q = _ip_buckets[key]
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= limit:
            retry_after = max(1, int(60 - (now_mono - q[0])))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many requests. Please wait {retry_after} seconds and try again.",
                headers={"Retry-After": str(retry_after)},
            )
        q.append(now_mono)


def _aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def enforce_otp_limits(db: Session, target: str, purpose: str) -> None:
    settings = get_settings()
    now = utc_now()

    if settings.OTP_RESEND_COOLDOWN_SECONDS > 0:
        latest = (
            db.query(OTPVerification)
            .filter(OTPVerification.target == target, OTPVerification.purpose == purpose)
            .order_by(OTPVerification.created_at.desc())
            .first()
        )
        if latest:
            elapsed = (now - _aware(latest.created_at)).total_seconds()
            if elapsed < settings.OTP_RESEND_COOLDOWN_SECONDS:
                wait_sec = max(1, int(settings.OTP_RESEND_COOLDOWN_SECONDS - elapsed))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {wait_sec} seconds before requesting another OTP.",
                    headers={"Retry-After": str(wait_sec)},
                )

    if settings.OTP_HOURLY_LIMIT_PER_TARGET > 0:
        one_hour_ago = now - timedelta(hours=1)
        hourly_count = (
            db.query(OTPVerification)
            .filter(OTPVerification.target == target, OTPVerification.created_at >= one_hour_ago)
            .count()
        )
        if hourly_count >= settings.OTP_HOURLY_LIMIT_PER_TARGET:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Hourly OTP request limit reached for this account. Please try again later.",
                headers={"Retry-After": "3600"},
            )
