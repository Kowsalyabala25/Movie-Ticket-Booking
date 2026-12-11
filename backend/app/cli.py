import argparse
import sys
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User
from app.services.background_jobs import cleanup_expired_locks_and_bookings


def create_superadmin(name: str, email: str, password: str, phone: str | None = None):
    db = SessionLocal()
    try:
        normalized = email.lower().strip()
        if db.query(User).filter(User.email == normalized).first():
            print(f"Error: User with email {normalized} already exists.", file=sys.stderr)
            sys.exit(1)
        user = User(
            full_name=name.strip(),
            email=normalized,
            phone=phone.strip() if phone else None,
            password_hash=hash_password(password),
            role="super_admin",
            is_email_verified=True,
            is_phone_verified=bool(phone),
        )
        db.add(user)
        db.commit()
        print(f"Super admin created successfully: {user.email} (id={user.id})")
    finally:
        db.close()


def run_cleanup():
    db = SessionLocal()
    try:
        stats = cleanup_expired_locks_and_bookings(db)
        print(f"Cleanup complete: {stats}")
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="CineWave Platform CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    cs = sub.add_parser("create-superadmin", help="Create initial platform super_admin account")
    cs.add_argument("--name", required=True)
    cs.add_argument("--email", required=True)
    cs.add_argument("--password", required=True)
    cs.add_argument("--phone", default=None)

    sub.add_parser("cleanup-expired-locks", help="Release expired seat locks and mark expired pending bookings")

    args = parser.parse_args()
    if args.command == "create-superadmin":
        create_superadmin(args.name, args.email, args.password, args.phone)
    elif args.command == "cleanup-expired-locks":
        run_cleanup()
