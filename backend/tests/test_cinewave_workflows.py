import hashlib
import hmac
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import Base, create_db_engine, get_db, normalize_database_url
from app.main import app
from app.services.background_jobs import cleanup_expired_locks_and_bookings
from app.services.rate_limit_service import reset_rate_limits
from sqlalchemy.orm import sessionmaker


@pytest.fixture()
def client(tmp_path, monkeypatch):
    reset_rate_limits()
    db_file = tmp_path / "test_cinewave.db"
    test_db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", test_db_url)
    monkeypatch.setenv("ENABLE_BACKGROUND_CLEANUP", "false")
    monkeypatch.setenv("BOOTSTRAP_SECRET", "test-bootstrap-secret")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-jwt-secret-key-at-least-32-chars")
    monkeypatch.setenv("QR_SIGNING_SECRET", "test-qr-signing-secret-32-chars")
    monkeypatch.setenv("RAZORPAY_KEY_ID", "rzp_test_123456")
    monkeypatch.setenv("RAZORPAY_KEY_SECRET", "rzp_test_secret_abcdef")
    monkeypatch.setenv("RAZORPAY_WEBHOOK_SECRET", "rzp_webhook_secret_xyz")
    get_settings.cache_clear()

    test_engine = create_db_engine(test_db_url)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    get_settings.cache_clear()


def _rzp_sig(order_id: str, payment_id: str, secret: str) -> str:
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def test_full_commercial_theatre_and_booking_workflow(client: TestClient):
    # 1. Bootstrap Super Admin
    resp = client.post(
        "/api/auth/bootstrap-superadmin",
        json={
            "bootstrap_secret": "test-bootstrap-secret",
            "full_name": "Platform Owner",
            "email": "owner@cinewave.in",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    super_token = resp.json()["access_token"]
    super_headers = {"Authorization": f"Bearer {super_token}"}

    # 2. Onboard Theatre A and Theatre B
    t_a_resp = client.post(
        "/api/platform/theatres",
        headers=super_headers,
        json={
            "name": "Regal Multiplex",
            "slug": "regal-mumbai",
            "custom_domain": "tickets.regalcinema.in",
            "legal_name": "Regal Cinemas Pvt Ltd",
            "gstin": "27AAACR1234F1Z5",
            "address": "Colaba Causeway",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pincode": "400001",
            "support_email": "help@regalcinema.in",
            "support_phone": "+919820012345",
            "convenience_fee_type": "percentage",
            "convenience_fee_value": "10.00",
            "admin_full_name": "Regal Admin",
            "admin_email": "admin@regalcinema.in",
            "admin_password": "RegalPassword123!",
        },
    )
    assert t_a_resp.status_code == 201, t_a_resp.text
    theatre_a = t_a_resp.json()

    t_b_resp = client.post(
        "/api/platform/theatres",
        headers=super_headers,
        json={
            "name": "Galaxy Screens",
            "slug": "galaxy-pune",
            "legal_name": "Galaxy Talkies LLP",
            "address": "FC Road",
            "city": "Pune",
            "state": "Maharashtra",
            "pincode": "411004",
            "support_email": "help@galaxyscreens.in",
            "support_phone": "+919820099999",
            "admin_full_name": "Galaxy Admin",
            "admin_email": "admin@galaxyscreens.in",
            "admin_password": "GalaxyPassword123!",
        },
    )
    assert t_b_resp.status_code == 201

    # Custom domain resolution check
    res_domain = client.get("/api/public/theatres/resolve", headers={"Host": "tickets.regalcinema.in"})
    assert res_domain.status_code == 200
    assert res_domain.json()["slug"] == "regal-mumbai"

    # Login Theatre A Admin
    adm_a_login = client.post(
        "/api/auth/login",
        json={"email": "admin@regalcinema.in", "password": "RegalPassword123!"},
    )
    assert adm_a_login.status_code == 200
    adm_a_headers = {"Authorization": f"Bearer {adm_a_login.json()['access_token']}"}

    # Login Theatre B Admin
    adm_b_login = client.post(
        "/api/auth/login",
        json={"email": "admin@galaxyscreens.in", "password": "GalaxyPassword123!"},
    )
    adm_b_headers = {"Authorization": f"Bearer {adm_b_login.json()['access_token']}"}

    # 3. Create Screen with VIP, Recliner, Premium, Regular + Aisle
    scr_resp = client.post(
        "/api/admin/screens",
        headers=adm_a_headers,
        json={
            "name": "Audi 1 IMAX",
            "screen_type": "IMAX",
            "seats": [
                {"row_label": "A", "col_number": 1, "seat_code": "A1", "category": "regular", "default_price": 95, "is_aisle": False},
                {"row_label": "A", "col_number": 2, "seat_code": "A-GAP-2", "category": "regular", "default_price": 95, "is_aisle": True},
                {"row_label": "A", "col_number": 3, "seat_code": "A2", "category": "premium", "default_price": 250, "is_aisle": False},
                {"row_label": "B", "col_number": 1, "seat_code": "B1", "category": "recliner", "default_price": 450, "is_aisle": False},
                {"row_label": "C", "col_number": 1, "seat_code": "C1", "category": "vip", "default_price": 600, "is_aisle": False},
            ],
        },
    )
    assert scr_resp.status_code == 201, scr_resp.text
    screen = scr_resp.json()
    assert screen["total_seats"] == 4
    seat_a1 = next(s for s in screen["seats"] if s["seat_code"] == "A1")
    seat_a2 = next(s for s in screen["seats"] if s["seat_code"] == "A2")
    seat_b1 = next(s for s in screen["seats"] if s["seat_code"] == "B1")

    # 4. Create Movie under Theatre A & verify isolation from Theatre B
    mov_resp = client.post(
        "/api/admin/movies",
        headers=adm_a_headers,
        json={
            "title": "Vikramaditya: The Horizon",
            "description": "An epic Indian sci-fi action thriller filmed for IMAX.",
            "poster_url": "https://cdn.example.com/posters/horizon.jpg",
            "trailer_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "duration_minutes": 150,
            "language": "Hindi",
            "genres": ["Action", "Sci-Fi"],
            "certificate": "UA",
            "release_date": "2026-12-01",
            "status": "running",
        },
    )
    assert mov_resp.status_code == 201
    movie = mov_resp.json()

    # Theatre B admin must NOT see Theatre A's movie in /admin/movies
    b_movies = client.get("/api/admin/movies", headers=adm_b_headers).json()
    assert len(b_movies) == 0

    # 5. Schedule Showtime & Verify Overlap Rejection
    future_start = datetime.now(timezone.utc) + timedelta(days=2)
    show_resp = client.post(
        "/api/admin/shows",
        headers=adm_a_headers,
        json={
            "screen_id": screen["id"],
            "movie_id": movie["id"],
            "start_time": future_start.isoformat(),
            "format": "IMAX",
            "category_prices": {"regular": 95, "premium": 250, "recliner": 450, "vip": 600},
        },
    )
    assert show_resp.status_code == 201, show_resp.text
    show = show_resp.json()

    overlap_resp = client.post(
        "/api/admin/shows",
        headers=adm_a_headers,
        json={
            "screen_id": screen["id"],
            "movie_id": movie["id"],
            "start_time": (future_start + timedelta(minutes=30)).isoformat(),
            "format": "IMAX",
        },
    )
    assert overlap_resp.status_code == 409

    # 6. Create Coupon & Staff Gate Scanner Account
    now = datetime.now(timezone.utc)
    coupon_resp = client.post(
        "/api/admin/coupons",
        headers=adm_a_headers,
        json={
            "code": "CINE20",
            "description": "20% off",
            "discount_type": "percentage",
            "discount_value": 20,
            "max_discount": 100,
            "min_order_amount": 100,
            "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=10)).isoformat(),
            "usage_limit": 50,
        },
    )
    assert coupon_resp.status_code == 201

    staff_resp = client.post(
        "/api/admin/staff",
        headers=adm_a_headers,
        json={
            "full_name": "Gate Staff 1",
            "email": "gate1@regalcinema.in",
            "password": "GatePassword123!",
            "role": "staff",
            "permissions": ["scan_tickets"],
        },
    )
    assert staff_resp.status_code == 201
    staff_login = client.post("/api/auth/login", json={"email": "gate1@regalcinema.in", "password": "GatePassword123!"})
    staff_headers = {"Authorization": f"Bearer {staff_login.json()['access_token']}"}

    # 7. Customer Registration + OTP Verification + Forgot/Reset Password
    captured_otps = []

    def fake_send_otp(channel: str, target: str, code: str, purpose: str):
        captured_otps.append((channel, target, code, purpose))
        return {"delivered": True, "channel": channel}

    with patch("app.api.routes.auth.send_otp_message", side_effect=fake_send_otp):
        reg_resp = client.post(
            "/api/auth/register",
            json={
                "full_name": "Priya Nair",
                "email": "priya@example.in",
                "phone": "+919876543210",
                "password": "CustomerPass123!",
                "otp_channel": "email",
            },
        )
        assert reg_resp.status_code == 201, reg_resp.text
        otp_code = captured_otps[-1][2]

        # Customer cannot login before OTP verification
        blocked_login = client.post("/api/auth/login", json={"email": "priya@example.in", "password": "CustomerPass123!"})
        assert blocked_login.status_code == 403

        # Verify OTP
        verify_resp = client.post(
            "/api/auth/verify-otp",
            json={"target": "priya@example.in", "code": otp_code, "purpose": "verify_account"},
        )
        assert verify_resp.status_code == 200
        cust_token = verify_resp.json()["access_token"]
        cust_headers = {"Authorization": f"Bearer {cust_token}"}

        # Forgot & Reset Password flow
        fp_resp = client.post("/api/auth/forgot-password", json={"target": "priya@example.in", "channel": "email"})
        assert fp_resp.status_code == 200
        reset_code = captured_otps[-1][2]
        rp_resp = client.post(
            "/api/auth/reset-password",
            json={"target": "priya@example.in", "code": reset_code, "new_password": "NewCustPass123!"},
        )
        assert rp_resp.status_code == 200

    # Register a second verified customer to test concurrency / double-booking prevention
    with patch("app.api.routes.auth.send_otp_message", side_effect=fake_send_otp):
        client.post(
            "/api/auth/register",
            json={
                "full_name": "Rohan Verma",
                "email": "rohan@example.in",
                "password": "CustomerPass123!",
                "otp_channel": "email",
            },
        )
        v2 = client.post(
            "/api/auth/verify-otp",
            json={"target": "rohan@example.in", "code": captured_otps[-1][2], "purpose": "verify_account"},
        )
        cust2_headers = {"Authorization": f"Bearer {v2.json()['access_token']}"}

    # 8. Customer 1 locks A1 (₹95 -> 12% GST) & A2 (₹250 -> 18% GST); Customer 2 is blocked!
    lock_resp = client.post(
        f"/api/bookings/shows/{show['id']}/lock-seats",
        headers=cust_headers,
        json={"seat_ids": [seat_a1["id"], seat_a2["id"]]},
    )
    assert lock_resp.status_code == 200, lock_resp.text
    lock_token = lock_resp.json()["lock_token"]

    conflict_lock = client.post(
        f"/api/bookings/shows/{show['id']}/lock-seats",
        headers=cust2_headers,
        json={"seat_ids": [seat_a1["id"]]},
    )
    assert conflict_lock.status_code == 409

    # 9. Pricing Quote with Coupon + Indian GST
    quote_resp = client.post(
        "/api/bookings/quote",
        headers=cust_headers,
        json={"show_id": show["id"], "seat_ids": [seat_a1["id"], seat_a2["id"]], "coupon_code": "CINE20"},
    )
    assert quote_resp.status_code == 200
    quote = quote_resp.json()
    assert quote["coupon_applied"] is True
    assert float(quote["base_amount"]) == 345.00
    assert float(quote["discount_amount"]) == 69.00  # 20% of 345
    assert float(quote["convenience_fee"]) == 34.50  # 10% of 345

    # 10. Create Booking + Razorpay Order + HMAC Payment Verify + QR & PDF Ticket
    booking_resp = client.post(
        "/api/bookings",
        headers=cust_headers,
        json={
            "show_id": show["id"],
            "seat_ids": [seat_a1["id"], seat_a2["id"]],
            "lock_token": lock_token,
            "coupon_code": "CINE20",
        },
    )
    assert booking_resp.status_code == 201, booking_resp.text
    booking = booking_resp.json()

    with patch("app.services.razorpay_service.RazorpayService.create_order") as mock_order:
        mock_order.return_value = {
            "id": "order_test_999",
            "amount": int(float(booking["total_amount"]) * 100),
            "currency": "INR",
        }
        ord_1 = client.post(
            "/api/payments/create-order",
            headers=cust_headers,
            json={"booking_id": booking["id"], "idempotency_key": "idem-key-001"},
        )
        assert ord_1.status_code == 200
        # Idempotency check: second call returns exact same order without calling Razorpay again
        ord_2 = client.post(
            "/api/payments/create-order",
            headers=cust_headers,
            json={"booking_id": booking["id"], "idempotency_key": "idem-key-001"},
        )
        assert ord_2.status_code == 200
        assert ord_2.json()["razorpay_order_id"] == "order_test_999"
        assert mock_order.call_count == 1

    # Invalid signature must fail
    bad_verify = client.post(
        "/api/payments/verify",
        headers=cust_headers,
        json={
            "booking_id": booking["id"],
            "razorpay_order_id": "order_test_999",
            "razorpay_payment_id": "pay_test_777",
            "razorpay_signature": "forged_signature",
        },
    )
    assert bad_verify.status_code == 400

    # Valid HMAC-SHA256 signature succeeds
    valid_sig = _rzp_sig("order_test_999", "pay_test_777", "rzp_test_secret_abcdef")
    with patch("app.services.razorpay_service.RazorpayService.fetch_payment", return_value={"id": "pay_test_777", "method": "upi"}), \
         patch("app.api.routes.payments.dispatch_booking_confirmation", return_value={"email_sent": True, "sms_sent": True, "errors": []}):
        good_verify = client.post(
            "/api/payments/verify",
            headers=cust_headers,
            json={
                "booking_id": booking["id"],
                "razorpay_order_id": "order_test_999",
                "razorpay_payment_id": "pay_test_777",
                "razorpay_signature": valid_sig,
            },
        )
        assert good_verify.status_code == 200, good_verify.text
        confirmed_booking = good_verify.json()["booking"]
        assert confirmed_booking["status"] == "confirmed"
        assert confirmed_booking["qr_token"].startswith("CW1|")
        assert confirmed_booking["invoice_number"].startswith("INV/CW/")

    # PDF Ticket & QR Image download check
    pdf_resp = client.get(f"/api/bookings/{booking['id']}/ticket-pdf", headers=cust_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content[:5] == b"%PDF-"

    qr_resp = client.get(f"/api/bookings/{booking['id']}/qr", headers=cust_headers)
    assert qr_resp.status_code == 200
    assert qr_resp.headers["content-type"] == "image/png"

    # 11. Staff QR Verification & Duplicate Entry Prevention
    scan_1 = client.post(
        "/api/scanner/verify",
        headers=staff_headers,
        json={"qr_code": confirmed_booking["qr_token"], "mark_used": True},
    )
    assert scan_1.status_code == 200
    assert scan_1.json()["valid"] is True
    assert scan_1.json()["status"] == "valid_entry"

    # Second scan must block duplicate entry
    scan_2 = client.post(
        "/api/scanner/verify",
        headers=staff_headers,
        json={"qr_code": confirmed_booking["qr_token"], "mark_used": True},
    )
    assert scan_2.status_code == 200
    assert scan_2.json()["valid"] is False
    assert scan_2.json()["status"] == "already_used"

    # Tampered QR must be rejected
    scan_bad = client.post(
        "/api/scanner/verify",
        headers=staff_headers,
        json={"qr_code": "CW1|FAKE|123|bad", "mark_used": True},
    )
    assert scan_bad.json()["valid"] is False
    assert scan_bad.json()["status"] == "invalid"

    # 12. Cancellation & Razorpay Refund on another booking (seat B1)
    lock_b1 = client.post(
        f"/api/bookings/shows/{show['id']}/lock-seats",
        headers=cust2_headers,
        json={"seat_ids": [seat_b1["id"]]},
    ).json()
    b2 = client.post(
        "/api/bookings",
        headers=cust2_headers,
        json={"show_id": show["id"], "seat_ids": [seat_b1["id"]], "lock_token": lock_b1["lock_token"]},
    ).json()
    with patch("app.services.razorpay_service.RazorpayService.create_order", return_value={"id": "order_b2", "amount": int(float(b2["total_amount"]) * 100), "currency": "INR"}):
        ord_b2 = client.post("/api/payments/create-order", headers=cust2_headers, json={"booking_id": b2["id"], "idempotency_key": "idem-key-b2-001"})
        assert ord_b2.status_code == 200, ord_b2.text

    # Test Razorpay Webhook confirmation path!
    webhook_payload = json.dumps({
        "event": "payment.captured",
        "payload": {"payment": {"entity": {"id": "pay_b2_webhook", "order_id": "order_b2", "method": "card"}}},
    }).encode("utf-8")
    wh_sig = hmac.new(b"rzp_webhook_secret_xyz", webhook_payload, hashlib.sha256).hexdigest()
    with patch("app.api.routes.payments.dispatch_booking_confirmation", return_value={"email_sent": True, "sms_sent": False, "errors": []}):
        wh_resp = client.post(
            "/api/payments/webhook",
            content=webhook_payload,
            headers={"X-Razorpay-Signature": wh_sig, "Content-Type": "application/json"},
        )
        assert wh_resp.status_code == 200

    # Cancel b2 and verify seat B1 becomes available again
    with patch("app.services.razorpay_service.RazorpayService.create_refund", return_value={"id": "rfnd_test_1", "status": "processed"}):
        cancel_resp = client.post(
            f"/api/bookings/{b2['id']}/cancel",
            headers=cust2_headers,
            json={"reason": "Change of plans"},
        )
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["status"] == "refunded"
        assert cancel_resp.json()["refund_amount"] > 0

    seats_after = client.get(f"/api/public/shows/{show['id']}/seats").json()["seats"]
    b1_after = next(s for s in seats_after if s["seat_code"] == "B1")
    assert b1_after["status"] == "available"

    # Scanning cancelled ticket must return cancelled
    scan_cancelled = client.post(
        "/api/scanner/verify",
        headers=staff_headers,
        json={"qr_code": b2["booking_code"], "mark_used": True},
    )
    assert scan_cancelled.json()["valid"] is False
    assert scan_cancelled.json()["status"] == "cancelled"

    # Verify Admin Dashboard KPIs
    dash = client.get("/api/admin/dashboard", headers=adm_a_headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["confirmed_bookings"] == 1
    assert dash.json()["kpis"]["tickets_sold"] == 2

    # Gate-only staff cannot read theatre coupons
    assert client.get("/api/admin/coupons", headers=staff_headers).status_code == 403

    # Theatre B admin scanning Theatre A ticket gets wrong_theatre
    wrong_scan = client.post(
        "/api/scanner/verify",
        headers=adm_b_headers,
        json={"qr_code": confirmed_booking["qr_token"], "mark_used": True},
    )
    assert wrong_scan.status_code == 200
    assert wrong_scan.json()["valid"] is False
    assert wrong_scan.json()["status"] == "wrong_theatre"


def test_lock_expiry_coupon_reapply_and_failure_handling(client: TestClient, monkeypatch):
    from app.models import ShowSeatState

    # Setup super admin + theatre + screen + movie + show + coupon + customer
    super_resp = client.post(
        "/api/auth/bootstrap-superadmin",
        json={"bootstrap_secret": "test-bootstrap-secret", "full_name": "Owner", "email": "owner2@cw.in", "password": "Password123!"},
    )
    s_headers = {"Authorization": f"Bearer {super_resp.json()['access_token']}"}
    client.post(
        "/api/platform/theatres",
        headers=s_headers,
        json={
            "name": "PVR Audit",
            "slug": "pvr-audit",
            "legal_name": "PVR Audit Ltd",
            "address": "MG Road",
            "city": "Bengaluru",
            "state": "Karnataka",
            "pincode": "560001",
            "support_email": "help@pvraudit.in",
            "support_phone": "+919900011122",
            "admin_full_name": "PVR Admin",
            "admin_email": "admin@pvraudit.in",
            "admin_password": "Password123!",
        },
    )
    adm_headers = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'email': 'admin@pvraudit.in', 'password': 'Password123!'}).json()['access_token']}"}
    scr = client.post(
        "/api/admin/screens",
        headers=adm_headers,
        json={
            "name": "Screen 1",
            "screen_type": "2D",
            "seats": [
                {"row_label": "A", "col_number": 1, "seat_code": "A1", "category": "premium", "default_price": 300, "is_aisle": False},
                {"row_label": "A", "col_number": 2, "seat_code": "A2", "category": "premium", "default_price": 300, "is_aisle": False},
            ],
        },
    ).json()
    mov = client.post(
        "/api/admin/movies",
        headers=adm_headers,
        json={
            "title": "Audit Film",
            "description": "Long enough description for audit validation check.",
            "poster_url": "https://cdn.example.com/p.jpg",
            "duration_minutes": 120,
            "language": "Kannada",
            "genres": ["Drama"],
            "certificate": "UA",
            "release_date": "2026-12-01",
            "status": "running",
        },
    ).json()
    now = datetime.now(timezone.utc)
    show1 = client.post("/api/admin/shows", headers=adm_headers, json={"screen_id": scr["id"], "movie_id": mov["id"], "start_time": (now + timedelta(days=1)).isoformat()}).json()
    show2 = client.post("/api/admin/shows", headers=adm_headers, json={"screen_id": scr["id"], "movie_id": mov["id"], "start_time": (now + timedelta(days=1, hours=4)).isoformat()}).json()

    # Overlap check on PUT /admin/shows/{id}
    overlap_upd = client.put(f"/api/admin/shows/{show2['id']}", headers=adm_headers, json={"start_time": (now + timedelta(days=1, minutes=30)).isoformat()})
    assert overlap_upd.status_code == 409

    # Invalid coupon date check
    bad_coupon = client.post(
        "/api/admin/coupons",
        headers=adm_headers,
        json={
            "code": "BADDATE",
            "discount_type": "flat",
            "discount_value": 50,
            "valid_from": (now + timedelta(days=5)).isoformat(),
            "valid_until": (now + timedelta(days=1)).isoformat(),
        },
    )
    assert bad_coupon.status_code == 400

    client.post(
        "/api/admin/coupons",
        headers=adm_headers,
        json={
            "code": "FLAT50",
            "discount_type": "flat",
            "discount_value": 50,
            "min_order_amount": 100,
            "valid_from": (now - timedelta(days=1)).isoformat(),
            "valid_until": (now + timedelta(days=5)).isoformat(),
        },
    )

    otps = []
    with patch("app.api.routes.auth.send_otp_message", side_effect=lambda channel, target, code, purpose: otps.append(code) or {"delivered": True}):
        client.post("/api/auth/register", json={"full_name": "Cust A", "email": "ca@in.com", "password": "Password123!"})
        ca_tok = client.post("/api/auth/verify-otp", json={"target": "ca@in.com", "code": otps[-1], "purpose": "verify_account"}).json()["access_token"]
        client.post("/api/auth/register", json={"full_name": "Cust B", "email": "cb@in.com", "password": "Password123!"})
        cb_tok = client.post("/api/auth/verify-otp", json={"target": "cb@in.com", "code": otps[-1], "purpose": "verify_account"}).json()["access_token"]

        # Security check: verify-otp with purpose=forgot_password must NOT issue access_token
        client.post("/api/auth/forgot-password", json={"target": "ca@in.com", "channel": "email"})
        fp_verify = client.post("/api/auth/verify-otp", json={"target": "ca@in.com", "code": otps[-1], "purpose": "forgot_password"}).json()
        assert "access_token" not in fp_verify

    ca_h = {"Authorization": f"Bearer {ca_tok}"}
    cb_h = {"Authorization": f"Bearer {cb_tok}"}

    seat_a1 = scr["seats"][0]["id"]
    # Lock with 0-minute TTL to simulate automatic seat-lock expiration
    monkeypatch.setenv("SEAT_LOCK_MINUTES", "-1")
    get_settings.cache_clear()
    expired_lock = client.post(f"/api/bookings/shows/{show1['id']}/lock-seats", headers=ca_h, json={"seat_ids": [seat_a1]}).json()

    # Reset TTL to 10 minutes
    monkeypatch.setenv("SEAT_LOCK_MINUTES", "10")
    get_settings.cache_clear()

    # Expired lock cannot create booking
    exp_book = client.post(f"/api/bookings", headers=ca_h, json={"show_id": show1["id"], "seat_ids": [seat_a1], "lock_token": expired_lock["lock_token"]})
    assert exp_book.status_code == 409

    # Public shows endpoint sees expired seat as available again, and Cust B can lock it
    shows_pub = client.get("/api/public/shows", params={"movie_id": mov["id"]}).json()
    assert shows_pub[0]["available_seats"] == 2

    cb_lock = client.post(f"/api/bookings/shows/{show1['id']}/lock-seats", headers=cb_h, json={"seat_ids": [seat_a1]})
    assert cb_lock.status_code == 200
    lock_tok = cb_lock.json()["lock_token"]

    # Create pending booking without coupon, create order, then re-apply FLAT50 coupon
    b_no_coupon = client.post("/api/bookings", headers=cb_h, json={"show_id": show1["id"], "seat_ids": [seat_a1], "lock_token": lock_tok}).json()
    with patch("app.services.razorpay_service.RazorpayService.create_order", return_value={"id": "order_old_amt", "amount": int(float(b_no_coupon["total_amount"]) * 100), "currency": "INR"}):
        ord_old = client.post("/api/payments/create-order", headers=cb_h, json={"booking_id": b_no_coupon["id"], "idempotency_key": "idem-old-001"}).json()
        assert ord_old["razorpay_order_id"] == "order_old_amt"

    b_with_coupon = client.post("/api/bookings", headers=cb_h, json={"show_id": show1["id"], "seat_ids": [seat_a1], "lock_token": lock_tok, "coupon_code": "FLAT50"}).json()
    assert b_with_coupon["id"] == b_no_coupon["id"]
    assert float(b_with_coupon["discount_amount"]) == 50.00
    assert float(b_with_coupon["total_amount"]) < float(b_no_coupon["total_amount"])

    # Create order again -> must supersede old order and issue new Razorpay order for discounted amount
    with patch("app.services.razorpay_service.RazorpayService.create_order", return_value={"id": "order_new_amt", "amount": int(float(b_with_coupon["total_amount"]) * 100), "currency": "INR"}):
        ord_new = client.post("/api/payments/create-order", headers=cb_h, json={"booking_id": b_with_coupon["id"], "idempotency_key": "idem-new-002"}).json()
        assert ord_new["razorpay_order_id"] == "order_new_amt"

    # Webhook payment.failed handling
    fail_body = json.dumps({"event": "payment.failed", "payload": {"payment": {"entity": {"id": "pay_fail_1", "order_id": "order_new_amt"}}}}).encode("utf-8")
    fail_sig = hmac.new(b"rzp_webhook_secret_xyz", fail_body, hashlib.sha256).hexdigest()
    fail_wh = client.post("/api/payments/webhook", content=fail_body, headers={"X-Razorpay-Signature": fail_sig, "Content-Type": "application/json"})
    assert fail_wh.status_code == 200

    # Cancelling show blocks seat map access
    client.put(f"/api/admin/shows/{show1['id']}", headers=adm_headers, json={"status": "cancelled"})
    assert client.get(f"/api/public/shows/{show1['id']}/seats").status_code == 400


def test_otp_rate_limits_background_cleanup_and_staff_permissions(client: TestClient, monkeypatch):
    # 1. Verify PostgreSQL URL normalization for psycopg v3
    assert normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"

    # 2. Verify X-Request-ID middleware header
    health = client.get("/api/health")
    assert health.status_code == 200
    assert "x-request-id" in health.headers

    # 3. Setup theatre + staff + show + customer
    super_resp = client.post(
        "/api/auth/bootstrap-superadmin",
        json={"bootstrap_secret": "test-bootstrap-secret", "full_name": "Owner", "email": "owner3@cw.in", "password": "Password123!"},
    )
    s_headers = {"Authorization": f"Bearer {super_resp.json()['access_token']}"}
    client.post(
        "/api/platform/theatres",
        headers=s_headers,
        json={
            "name": "INOX Test",
            "slug": "inox-test",
            "legal_name": "INOX Test Ltd",
            "address": "Bandra",
            "city": "Mumbai",
            "state": "Maharashtra",
            "pincode": "400050",
            "support_email": "help@inoxtest.in",
            "support_phone": "+919900022233",
            "admin_full_name": "INOX Admin",
            "admin_email": "admin@inoxtest.in",
            "admin_password": "Password123!",
        },
    )
    adm_login = client.post("/api/auth/login", json={"email": "admin@inoxtest.in", "password": "Password123!"}).json()
    adm_headers = {"Authorization": f"Bearer {adm_login['access_token']}"}
    adm_id = adm_login["user"]["id"]

    # Self-suspension & self-demotion guard
    assert client.patch(f"/api/admin/staff/{adm_id}", headers=adm_headers, json={"is_active": False}).status_code == 400
    assert client.patch(f"/api/admin/staff/{adm_id}", headers=adm_headers, json={"role": "staff"}).status_code == 400

    # Create staff & update permissions via PATCH
    st = client.post(
        "/api/admin/staff",
        headers=adm_headers,
        json={"full_name": "Staff 1", "email": "s1@inoxtest.in", "password": "Password123!", "role": "staff", "permissions": ["scan_tickets"]},
    ).json()
    upd_st = client.patch(
        f"/api/admin/staff/{st['id']}",
        headers=adm_headers,
        json={"permissions": ["scan_tickets", "manage_coupons"]},
    )
    assert upd_st.status_code == 200
    assert set(upd_st.json()["permissions"]) == {"scan_tickets", "manage_coupons"}

    # Updated staff can now access coupons
    s1_tok = client.post("/api/auth/login", json={"email": "s1@inoxtest.in", "password": "Password123!"}).json()["access_token"]
    assert client.get("/api/admin/coupons", headers={"Authorization": f"Bearer {s1_tok}"}).status_code == 200

    # 4. OTP Resend Cooldown & IP Rate Limiting
    otps = []
    with patch("app.api.routes.auth.send_otp_message", side_effect=lambda channel, target, code, purpose: otps.append(code) or {"delivered": True}):
        reg = client.post("/api/auth/register", json={"full_name": "Otp User", "email": "otpuser@in.com", "password": "Password123!"})
        assert reg.status_code == 201

        # Immediate resend must trigger 429 cooldown with Retry-After
        resend_fast = client.post("/api/auth/resend-otp", json={"target": "otpuser@in.com", "channel": "email", "purpose": "verify_account"})
        assert resend_fast.status_code == 429
        assert "retry-after" in resend_fast.headers

        # Verify OTP then test IP rate limiting
        ver = client.post("/api/auth/verify-otp", json={"target": "otpuser@in.com", "code": otps[-1], "purpose": "verify_account"})
        assert ver.status_code == 200
        cust_h = {"Authorization": f"Bearer {ver.json()['access_token']}"}

    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MINUTE", "2")
    get_settings.cache_clear()
    reset_rate_limits()
    assert client.post("/api/auth/login", json={"email": "otpuser@in.com", "password": "Password123!"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "otpuser@in.com", "password": "Password123!"}).status_code == 200
    assert client.post("/api/auth/login", json={"email": "otpuser@in.com", "password": "Password123!"}).status_code == 429

    # 5. Background Seat-Lock & Expired Pending-Booking Cleanup Job
    scr = client.post(
        "/api/admin/screens",
        headers=adm_headers,
        json={"name": "Audi 1", "screen_type": "2D", "seats": [{"row_label": "A", "col_number": 1, "seat_code": "A1", "category": "regular", "default_price": 150, "is_aisle": False}]},
    ).json()
    mov = client.post(
        "/api/admin/movies",
        headers=adm_headers,
        json={"title": "Cleanup Film", "description": "Testing background lock cleanup sweep.", "poster_url": "https://cdn.example.com/c.jpg", "duration_minutes": 100, "language": "Hindi", "genres": ["Action"], "certificate": "U", "release_date": "2026-12-01", "status": "running"},
    ).json()
    show = client.post("/api/admin/shows", headers=adm_headers, json={"screen_id": scr["id"], "movie_id": mov["id"], "start_time": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}).json()

    # Lock seat with -1 min TTL and attach pending booking directly via DB override
    monkeypatch.setenv("SEAT_LOCK_MINUTES", "10")
    get_settings.cache_clear()
    lk = client.post(f"/api/bookings/shows/{show['id']}/lock-seats", headers=cust_h, json={"seat_ids": [scr["seats"][0]["id"]]}).json()
    bk = client.post("/api/bookings", headers=cust_h, json={"show_id": show["id"], "seat_ids": [scr["seats"][0]["id"]], "lock_token": lk["lock_token"]}).json()

    # Force expiry timestamps into the past and run background cleanup job
    db_gen = app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        from app.models import Booking, ShowSeatState
        past = datetime.now(timezone.utc) - timedelta(minutes=5)
        db.query(ShowSeatState).filter(ShowSeatState.show_id == show["id"]).update({"lock_expires_at": past})
        db.query(Booking).filter(Booking.id == bk["id"]).update({"lock_expires_at": past})
        db.commit()

        stats = cleanup_expired_locks_and_bookings(db)
        assert stats["released_seats"] == 1
        assert stats["expired_bookings"] == 1

        refreshed_bk = db.query(Booking).filter(Booking.id == bk["id"]).first()
        refreshed_seat = db.query(ShowSeatState).filter(ShowSeatState.show_id == show["id"]).first()
        assert refreshed_bk.status == "expired"
        assert refreshed_seat.status == "available"
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass
