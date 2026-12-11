from datetime import timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_otp_code,
    hash_otp,
    hash_password,
    utc_now,
    verify_otp_hash,
    verify_password,
)
from app.models import OTPVerification, User
from app.schemas.auth import (
    BootstrapSuperAdminRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshTokenRequest,
    RegisterRequest,
    ResendOTPRequest,
    ResetPasswordRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserOut,
    VerifyOTPRequest,
)
from app.services.notification_service import NotificationDeliveryError, send_otp_message
from app.services.rate_limit_service import enforce_ip_rate_limit, enforce_otp_limits

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _aware(dt):
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _issue_otp(db: Session, user: User, channel: str, target: str, purpose: str) -> dict:
    enforce_otp_limits(db, target, purpose)

    # Invalidate previous unused OTPs for same target & purpose
    db.query(OTPVerification).filter(
        OTPVerification.target == target,
        OTPVerification.purpose == purpose,
        OTPVerification.is_used.is_(False),
    ).update({"is_used": True})

    code = generate_otp_code(6)
    otp = OTPVerification(
        user_id=user.id,
        target=target,
        channel=channel,
        purpose=purpose,
        code_hash=hash_otp(code),
        expires_at=utc_now() + timedelta(minutes=10),
    )
    db.add(otp)
    db.flush()

    try:
        delivery = send_otp_message(channel=channel, target=target, code=code, purpose=purpose)
    except NotificationDeliveryError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to deliver OTP via {channel}: {exc}",
        )
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to send OTP via {channel}: {exc}",
        )
    return delivery


@router.post("/bootstrap-superadmin", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def bootstrap_superadmin(payload: BootstrapSuperAdminRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    if not settings.BOOTSTRAP_SECRET:
        raise HTTPException(status_code=403, detail="BOOTSTRAP_SECRET is not configured.")
    if payload.bootstrap_secret != settings.BOOTSTRAP_SECRET:
        raise HTTPException(status_code=403, detail="Invalid bootstrap secret.")

    existing = db.query(User).filter(User.role == "super_admin").first()
    if existing:
        raise HTTPException(status_code=409, detail="Platform super_admin already exists.")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role="super_admin",
        is_email_verified=True,
        is_phone_verified=bool(payload.phone),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.theatre_id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_register")
    email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    if payload.otp_channel == "sms" and not payload.phone:
        raise HTTPException(status_code=400, detail="Phone number is required when otp_channel is 'sms'.")

    user = User(
        full_name=payload.full_name.strip(),
        email=email,
        phone=payload.phone.strip() if payload.phone else None,
        password_hash=hash_password(payload.password),
        role="customer",
        is_email_verified=False,
        is_phone_verified=False,
    )
    db.add(user)
    db.flush()

    target = user.phone if payload.otp_channel == "sms" else user.email
    delivery = _issue_otp(db, user, payload.otp_channel, target, "verify_account")
    db.commit()

    return {
        "message": f"Account created. Please verify the 6-digit OTP sent to {target}.",
        "target": target,
        "channel": payload.otp_channel,
        "delivery": delivery,
    }


@router.post("/verify-otp")
def verify_otp(payload: VerifyOTPRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_verify_otp")
    target = payload.target.lower().strip() if "@" in payload.target else payload.target.strip()
    otp = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.target == target,
            OTPVerification.purpose == payload.purpose,
            OTPVerification.is_used.is_(False),
        )
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if not otp:
        raise HTTPException(status_code=400, detail="No active OTP found. Please request a new code.")

    if _aware(otp.expires_at) < utc_now():
        otp.is_used = True
        db.commit()
        raise HTTPException(status_code=400, detail="OTP has expired. Please request a new code.")

    if otp.attempts >= 5:
        otp.is_used = True
        db.commit()
        raise HTTPException(status_code=429, detail="Maximum OTP verification attempts exceeded.")

    if not verify_otp_hash(payload.code, otp.code_hash):
        otp.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect OTP code.")

    otp.is_used = True
    user = db.query(User).filter(User.id == otp.user_id).first()
    if user and payload.purpose == "verify_account":
        if otp.channel == "email":
            user.is_email_verified = True
        else:
            user.is_phone_verified = True
    db.commit()

    if user and payload.purpose == "verify_account":
        return TokenResponse(
            access_token=create_access_token(user.id, user.role, user.theatre_id),
            refresh_token=create_refresh_token(user.id),
            user=UserOut.model_validate(user),
        )
    return {"message": "OTP verified successfully."}


@router.post("/resend-otp")
def resend_otp(payload: ResendOTPRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_resend_otp")
    target = payload.target.lower().strip() if "@" in payload.target else payload.target.strip()
    user = (
        db.query(User)
        .filter((User.email == target) | (User.phone == target))
        .first()
    )
    if not user:
        raise HTTPException(status_code=404, detail="No account found for the given target.")

    delivery = _issue_otp(db, user, payload.channel, target, payload.purpose)
    db.commit()
    return {"message": f"OTP sent to {target}.", "delivery": delivery}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_login")
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been suspended.")

    if user.role == "customer" and not (user.is_email_verified or user.is_phone_verified):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account verification pending. Please verify your OTP before signing in.",
        )

    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.theatre_id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_forgot_password")
    target = payload.target.lower().strip() if "@" in payload.target else payload.target.strip()
    user = db.query(User).filter((User.email == target) | (User.phone == target)).first()
    if not user:
        raise HTTPException(status_code=404, detail="No account registered with this email or phone.")

    delivery = _issue_otp(db, user, payload.channel, target, "forgot_password")
    db.commit()
    return {"message": f"Password reset OTP sent via {payload.channel}.", "delivery": delivery}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    enforce_ip_rate_limit(request, "auth_reset_password")
    target = payload.target.lower().strip() if "@" in payload.target else payload.target.strip()
    otp = (
        db.query(OTPVerification)
        .filter(
            OTPVerification.target == target,
            OTPVerification.purpose == "forgot_password",
            OTPVerification.is_used.is_(False),
        )
        .order_by(OTPVerification.created_at.desc())
        .first()
    )
    if not otp or _aware(otp.expires_at) < utc_now():
        raise HTTPException(status_code=400, detail="Reset OTP is invalid or expired.")

    if otp.attempts >= 5:
        otp.is_used = True
        db.commit()
        raise HTTPException(status_code=429, detail="Maximum attempts exceeded.")

    if not verify_otp_hash(payload.code, otp.code_hash):
        otp.attempts += 1
        db.commit()
        raise HTTPException(status_code=400, detail="Incorrect reset OTP code.")

    user = db.query(User).filter(User.id == otp.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    otp.is_used = True
    db.commit()
    return {"message": "Password reset successfully. You can now sign in with your new password."}


@router.post("/refresh", response_model=TokenResponse)
def refresh_token(payload: RefreshTokenRequest, db: Session = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token)
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")
    if decoded.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type.")

    user = db.query(User).filter(User.id == decoded.get("sub"), User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found.")

    return TokenResponse(
        access_token=create_access_token(user.id, user.role, user.theatre_id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.get("/me", response_model=UserOut)
def get_me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(payload: UpdateProfileRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        user.phone = payload.phone.strip()
    db.commit()
    db.refresh(user)
    return user
