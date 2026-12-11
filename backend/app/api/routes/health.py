from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db

router = APIRouter(prefix="/health", tags=["Health & Integrations"])


@router.get("")
def health_check(db: Session = Depends(get_db)):
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database_connected": db_ok,
    }


@router.get("/integrations")
def integrations_status(db: Session = Depends(get_db)):
    settings = get_settings()
    db_ok = False
    dialect = "unknown"
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
        dialect = db.bind.dialect.name if db.bind else "unknown"
    except Exception:
        db_ok = False

    return {
        "database": {"connected": db_ok, "dialect": dialect},
        "razorpay": {
            "configured": settings.is_razorpay_configured,
            "webhook_configured": bool(settings.RAZORPAY_WEBHOOK_SECRET),
        },
        "smtp_email": {"configured": settings.is_smtp_configured},
        "sms": {
            "provider": settings.SMS_PROVIDER,
            "configured": settings.is_sms_configured,
        },
    }
