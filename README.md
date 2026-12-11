# CineWave — Commercial Cinema Ticketing & Theatre Management Platform

Production-grade, multi-tenant movie ticket booking web application built for Indian movie theatres.

## Core Capabilities
- **Multi-Theatre Tenancy & Custom Domains**: Separate data, branding, logos, theme colors, GSTIN, convenience fees, cancellation policies, and admin portals per theatre.
- **Customer Booking Flow**: Registration & login with real Email/SMS OTP verification, forgot/reset password, movie discovery & search, trailer modal, theatre/date/showtime selection, interactive seating layout (`Regular`, `Premium`, `Recliner`, `VIP`), concurrency-safe `SELECT ... FOR UPDATE` 10-minute seat locking, coupon validation, and Indian CGST/SGST calculation.
- **Razorpay India Integration**: Live order creation with idempotency keys, HMAC-SHA256 signature verification, webhook event processing (`payment.captured`, `payment.failed`, `refund.processed`), and policy-driven cancellation refunds.
- **QR e-Tickets & SAC 999641 GST Invoices**: HMAC-signed QR codes, downloadable PDF tickets with itemized CGST/SGST tax invoices (`ReportLab`), and automatic Email/SMS ticket dispatch.
- **Theatre Admin Console**: KPI dashboard, movie catalog CRUD, visual screen & seat layout designer, overlap-protected showtime scheduler, coupon builder, customer bookings & refund manager, and staff permissions.
- **Staff Gate QR Verification**: Camera (`html5-qrcode`) and USB scanner interface with duplicate-entry blocking and audit logs.

## Local Development

### 1. Backend (FastAPI + PostgreSQL)
```bash
cd backend
cp .env.example .env
# Edit .env with your PostgreSQL DATABASE_URL, Razorpay keys, SMTP, and SMS credentials
python -m venv .venv
.\.venv\Scripts\activate  # or source .venv/bin/activate on Linux/Mac
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend (React + Vite + Tailwind CSS)
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

### 3. Tests
```bash
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

See [API_DOCS.md](./API_DOCS.md) and [DEPLOYMENT.md](./DEPLOYMENT.md) for full API reference and Vercel/Render/PostgreSQL production deployment instructions.
