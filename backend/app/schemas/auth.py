from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = Field(default=None, min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    otp_channel: str = Field(default="email", pattern="^(email|sms)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerifyOTPRequest(BaseModel):
    target: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=6, max_length=6)
    purpose: str = Field(default="verify_account", pattern="^(verify_account|forgot_password)$")


class ResendOTPRequest(BaseModel):
    target: str = Field(min_length=3, max_length=255)
    channel: str = Field(default="email", pattern="^(email|sms)$")
    purpose: str = Field(default="verify_account", pattern="^(verify_account|forgot_password)$")


class ForgotPasswordRequest(BaseModel):
    target: str = Field(min_length=3, max_length=255)
    channel: str = Field(default="email", pattern="^(email|sms)$")


class ResetPasswordRequest(BaseModel):
    target: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=6, max_length=6)
    new_password: str = Field(min_length=8, max_length=128)


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    phone: Optional[str] = Field(default=None, min_length=10, max_length=20)


class UserOut(BaseModel):
    id: str
    full_name: str
    email: str
    phone: Optional[str] = None
    role: str
    theatre_id: Optional[str] = None
    permissions: List[str] = []
    is_email_verified: bool
    is_phone_verified: bool
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class BootstrapSuperAdminRequest(BaseModel):
    bootstrap_secret: str
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(min_length=8, max_length=128)
