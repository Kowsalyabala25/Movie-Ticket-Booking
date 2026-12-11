# CineWave API Documentation

Base URL: `https://api.your-domain.com/api` (or `http://localhost:8000/api` locally)  
Interactive Swagger UI: `/docs`  
ReDoc: `/redoc`

All protected endpoints use `Authorization: Bearer <access_token>`.  
Multi-tenant theatre context can be resolved via custom `Host` domain, `X-Theatre-Slug` header, or `X-Theatre-ID` header (for `super_admin`).

---

## 1. Health & Integration Verification
- `GET /health` — Database connectivity check.
- `GET /health/integrations` — Checks readiness of PostgreSQL, Razorpay keys/webhook secret, SMTP Email, and SMS Provider (MSG91 / Twilio).

## 2. Authentication & Accounts (`/auth`)
- `POST /auth/bootstrap-superadmin` — First-run super-admin creation (requires `BOOTSTRAP_SECRET` from env).
- `POST /auth/register` — Registers a customer and dispatches a 6-digit OTP via `email` or `sms`.
- `POST /auth/verify-otp` — Verifies OTP hash and activates account, returning JWT access + refresh tokens.
- `POST /auth/resend-otp` — Re-issues a 6-digit OTP.
- `POST /auth/login` — Email & password login returning JWT tokens.
- `POST /auth/forgot-password` — Dispatches password-reset OTP.
- `POST /auth/reset-password` — Verifies reset OTP and updates bcrypt password hash.
- `POST /auth/refresh` — Exchanges refresh token for fresh access + refresh tokens.
- `GET /auth/me` — Fetch current user profile.
- `PATCH /auth/me` — Update customer name / phone.

## 3. Public Cinema & Showtime Discovery (`/public`)
- `GET /public/theatres` — List active theatres (`?city=&q=`).
- `GET /public/theatres/resolve` — Resolve theatre branding/config from `Host` custom domain or `?slug=`.
- `GET /public/movies` — Search & filter movies (`?status=running|upcoming&city=&language=&genre=&q=&theatre_slug=`).
- `GET /public/movies/{movie_id}` — Movie metadata, cast, trailer, and theatre info.
- `GET /public/shows` — List scheduled showtimes (`?movie_id=&theatre_id=&show_date=`) with live available seat counts.
- `GET /public/shows/{show_id}/seats` — Real-time seat layout grouped by category (`regular`, `premium`, `recliner`, `vip`), prices, and availability (`available`, `locked`, `booked`, `aisle`). Automatically releases expired locks.

## 4. Seat Locking, Bookings, QR & PDF Invoices (`/bookings`)
- `POST /bookings/shows/{show_id}/lock-seats` — Concurrency-safe (`SELECT ... FOR UPDATE`) 10-minute seat hold. Returns `lock_token` and `expires_at`.
- `POST /bookings/quote` — Validates coupon and computes exact Indian GST breakdown (Ticket base fare, discount, convenience fee, Ticket CGST/SGST 12%/18%, Fee GST 18%, Total).
- `POST /bookings` — Creates `pending_payment` booking validated against `lock_token`.
- `GET /bookings/my` — Customer's booking history with payment & refund details.
- `GET /bookings/{booking_id}` — Detailed booking & invoice summary.
- `GET /bookings/{booking_id}/ticket-pdf` — Downloads commercial PDF e-Ticket & SAC 999641 Tax Invoice.
- `GET /bookings/{booking_id}/qr` — Downloads PNG QR code image.
- `POST /bookings/{booking_id}/cancel` — Evaluates theatre cutoff hours & refund percentage, triggers Razorpay refund, and releases seats.

## 5. Razorpay Payments & Webhooks (`/payments`)
- `POST /payments/create-order` — Idempotent (`idempotency_key`) Razorpay order creation in INR paise.
- `POST /payments/verify` — Verifies HMAC-SHA256 `razorpay_signature`, confirms booking, issues GST `invoice_number` and signed `qr_token`, marks seats `booked`, and sends PDF ticket via Email & SMS.
- `POST /payments/webhook` — Verifies `X-Razorpay-Signature` header and processes `payment.captured`, `payment.failed`, and `refund.processed`.

## 6. Platform & Theatre Admin (`/platform`, `/admin`)
- `GET /platform/theatres` — (`super_admin`) List all onboarded theatres.
- `POST /platform/theatres` — (`super_admin`) Onboard new theatre + initial `theatre_admin`.
- `GET /admin/dashboard` — Theatre KPIs, upcoming show occupancy, recent bookings.
- `GET /admin/theatre` & `PUT /admin/theatre` — Branding, custom domain, GSTIN, fee & GST slabs, cancellation policy, support info.
- `GET /admin/screens`, `POST /admin/screens`, `PUT /admin/screens/{screen_id}` — Screen & interactive seating layout management.
- `GET /admin/movies`, `POST /admin/movies`, `PUT /admin/movies/{movie_id}`, `DELETE /admin/movies/{movie_id}` — Theatre movie catalog CRUD.
- `GET /admin/shows`, `POST /admin/shows`, `PUT /admin/shows/{show_id}` — Showtime scheduling with screen overlap detection.
- `GET /admin/coupons`, `POST /admin/coupons`, `PATCH /admin/coupons/{coupon_id}/toggle` — Promotional coupon management.
- `GET /admin/bookings` — Theatre-wide bookings, customer contact details, payment IDs & refunds.
- `GET /admin/staff`, `POST /admin/staff`, `PATCH /admin/staff/{staff_id}` — Staff accounts & granular permissions.

## 7. Staff QR Gate Verification (`/scanner`)
- `POST /scanner/verify` — Verifies HMAC-signed QR (`CW1|...`) or Booking Code, enforces single-use entry, rejects cancelled/invalid/wrong-theatre tickets, and records audit logs.
- `GET /scanner/logs` — Recent gate scan audit log.
