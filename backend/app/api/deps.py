from typing import List, Optional
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token
from app.models import Theatre, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    try:
        payload = decode_token(credentials.credentials)
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token.")

    if payload.get("type") != "access":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type.")

    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account inactive or not found.")
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    if not credentials or not credentials.credentials:
        return None
    try:
        return get_current_user(credentials=credentials, db=db)
    except HTTPException:
        return None


def require_roles(*roles: str):
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of roles: {', '.join(roles)}",
            )
        return user
    return _checker


def require_permission(permission: str):
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role == "super_admin":
            return user
        if user.role == "theatre_admin":
            return user
        if user.role == "staff" and permission in (user.permissions or []):
            return user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required permission: {permission}",
        )
    return _checker


def resolve_admin_theatre_id(
    user: User,
    x_theatre_id: Optional[str] = Header(default=None, alias="X-Theatre-ID"),
) -> str:
    if user.role == "super_admin":
        if x_theatre_id:
            return x_theatre_id
        if user.theatre_id:
            return user.theatre_id
        raise HTTPException(status_code=400, detail="X-Theatre-ID header required for super_admin.")
    if not user.theatre_id:
        raise HTTPException(status_code=403, detail="Account is not assigned to a theatre.")
    return user.theatre_id


def resolve_tenant_from_request(
    request: Request,
    db: Session,
    theatre_slug: Optional[str] = None,
) -> Optional[Theatre]:
    if theatre_slug:
        return db.query(Theatre).filter(Theatre.slug == theatre_slug, Theatre.is_active.is_(True)).first()

    header_slug = request.headers.get("X-Theatre-Slug")
    if header_slug:
        return db.query(Theatre).filter(Theatre.slug == header_slug, Theatre.is_active.is_(True)).first()

    host = (request.headers.get("host") or "").split(":")[0].lower()
    if host and host not in ("localhost", "127.0.0.1"):
        theatre = db.query(Theatre).filter(Theatre.custom_domain == host, Theatre.is_active.is_(True)).first()
        if theatre:
            return theatre
    return None
