# CineWave Production Deployment Guide & Commercial Checklist

## Architecture Overview
- **Frontend**: React + Vite + Tailwind CSS (Vercel)
- **Backend**: Python 3.11 + FastAPI + Uvicorn + Alembic (`backend/render.yaml` ready)
- **Database**: PostgreSQL 15+ (Render Postgres, Neon, Supabase, or AWS RDS)
- **Background Seat-Lock Cleanup**: In-process async loop (`ENABLE_BACKGROUND_CLEANUP=true`) + multi-worker Cron Job (`python -m app.cli cleanup-expired-locks`)
- **Payments**: Razorpay (India — UPI, Cards, NetBanking, Webhooks, Refunds)
- **Email**: SMTP TLS (Amazon SES, Postmark, Brevo, Google Workspace)
- **SMS**: MSG91 (Indian DLT OTP & transactional SMS) or Twilio

---

## Exact Environment Variables Required

### Backend (`backend/.env` or Render Environment)
| Variable | Required | Example / Notes |
|---|---|---|
| `ENVIRONMENT` | Yes | `production` |
| `LOG_FORMAT` | Yes | `json` |
| `LOG_LEVEL` | Yes | `INFO` |
| `DATABASE_URL` | Yes | `postgresql+psycopg://USER:PASS@HOST:5432/cinewave?sslmode=require` |
| `FRONTEND_URL` | Yes | `https://cinewave.in` |
| `CORS_ORIGINS` | Yes | `https://cinewave.in,https://tickets.yourtheatre.in` |
| `JWT_SECRET_KEY` | Yes | 64-char random hex (`openssl rand -hex 32`) |
| `JWT_ALGORITHM` | Yes | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Yes | `60` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Yes | `7` |
| `QR_SIGNING_SECRET` | Yes | Separate 64-char random hex |
| `BOOTSTRAP_SECRET` | First Run | Secret for `POST /api/auth/bootstrap-superadmin` |
| `RAZORPAY_KEY_ID` | Yes | `rzp_test_...` (staging) or `rzp_live_...` (prod) |
| `RAZORPAY_KEY_SECRET` | Yes | Razorpay key secret |
| `RAZORPAY_WEBHOOK_SECRET` | Yes | Razorpay webhook signing secret |
| `SMTP_HOST` | Yes | e.g. `email-smtp.ap-south-1.amazonaws.com` |
| `SMTP_PORT` | Yes | `587` |
| `SMTP_USER` | Yes | SMTP username |
| `SMTP_PASSWORD` | Yes | SMTP password |
| `SMTP_FROM_EMAIL` | Yes | `tickets@yourdomain.in` |
| `SMTP_FROM_NAME` | Yes | `CineWave Tickets` |
| `SMTP_USE_TLS` | Yes | `true` |
| `SMS_PROVIDER` | Yes | `msg91` or `twilio` |
| `MSG91_AUTH_KEY` | If `msg91` | MSG91 Auth Key |
| `MSG91_SENDER_ID` | If `msg91` | 6-char DLT Sender ID (`CINEWV`) |
| `MSG91_OTP_TEMPLATE_ID` | If `msg91` | DLT-approved OTP template ID |
| `MSG91_BOOKING_TEMPLATE_ID` | If `msg91` | DLT-approved booking confirmation template ID |
| `TWILIO_ACCOUNT_SID` | If `twilio` | Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | If `twilio` | Twilio Auth Token |
| `TWILIO_FROM_NUMBER` | If `twilio` | E.164 sender number |
| `SEAT_LOCK_MINUTES` | Yes | `10` |
| `SEAT_LOCK_CLEANUP_INTERVAL_SECONDS` | Yes | `60` |
| `ENABLE_BACKGROUND_CLEANUP` | Yes | `true` |
| `OTP_RESEND_COOLDOWN_SECONDS` | Yes | `60` |
| `OTP_HOURLY_LIMIT_PER_TARGET` | Yes | `5` |
| `AUTH_RATE_LIMIT_PER_MINUTE` | Yes | `30` |

### Frontend (`frontend/.env` or Vercel Environment)
| Variable | Required | Example |
|---|---|---|
| `VITE_API_BASE_URL` | Yes | `https://api.yourdomain.in/api` |
| `VITE_RAZORPAY_KEY_ID` | Yes | Same `RAZORPAY_KEY_ID` as backend |

---

## Deployment Steps

### 1. Deploy PostgreSQL & Backend (Render)
1. Use `render.yaml` at the repository root via **Render Blueprints**, or create a PostgreSQL database and Python Web Service manually.
2. Build Command: `pip install -r requirements.txt && alembic upgrade head`
3. Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 2`
4. Enable the `cinewave-seat-lock-cleanup` cron job (`*/5 * * * *`) running `python -m app.cli cleanup-expired-locks`.

### 2. Configure Database Backups
- Enable managed automated daily snapshots on Render Postgres / RDS, **and** schedule `./scripts/backup_postgres.sh` (with `BACKUP_S3_URI` for off-site object storage) and verify recovery periodically with `./scripts/restore_postgres.sh`.

### 3. Deploy Frontend (Vercel)
1. Import `frontend/` in Vercel (`vercel.json` is included for SPA rewrites).
2. Set `VITE_API_BASE_URL` and `VITE_RAZORPAY_KEY_ID`.
3. Add any theatre custom domains (e.g. `tickets.regalcinema.in`) to Vercel Domains and `CORS_ORIGINS`.

### 4. Pre-Launch Live Verification Checklist (Required Before Onboarding Paid Theatres)
1. Confirm `GET /api/health/integrations` shows `connected: true` (`postgresql`) and `configured: true` for Razorpay, SMTP, and SMS.
2. Run `alembic upgrade head` against PostgreSQL and test concurrent seat-locking across two browser sessions (`SELECT ... FOR UPDATE`).
3. Verify live SMTP & Indian DLT SMS OTP delivery for registration and forgot-password, plus cooldown (`429` within 60s).
4. Complete a Razorpay **test-mode** checkout (UPI/Card), confirm `POST /api/payments/webhook` receives `payment.captured`, verify PDF GST invoice attachment delivery, and test a cancellation refund.
5. Test `/scanner` on a real smartphone over **HTTPS** (`https://...`) with camera permission granted, scanning a confirmed QR ticket and verifying duplicate-scan blocking.
6. Test desktop and mobile viewports across customer booking, seat map, checkout, admin tabs, and staff permission editing.
