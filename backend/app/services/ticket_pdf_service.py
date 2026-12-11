from io import BytesIO
from zoneinfo import ZoneInfo
import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from app.models import Booking, Movie, Screen, Show, Theatre, User

IST = ZoneInfo("Asia/Kolkata")


def generate_qr_png_bytes(payload: str) -> bytes:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def generate_ticket_and_gst_invoice_pdf(
    booking: Booking,
    theatre: Theatre,
    show: Show,
    movie: Movie,
    screen: Screen,
    customer: User,
) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4

    # Header Band
    c.setFillColor(colors.HexColor("#0d0f17"))
    c.rect(0, height - 42 * mm, width, 42 * mm, fill=1, stroke=0)

    c.setFillColor(colors.HexColor("#fbbf24"))
    c.setFont("Helvetica-Bold", 20)
    c.drawString(18 * mm, height - 18 * mm, theatre.name)

    c.setFillColor(colors.white)
    c.setFont("Helvetica", 10)
    c.drawString(18 * mm, height - 25 * mm, f"{theatre.address}, {theatre.city}, {theatre.state} - {theatre.pincode}")
    c.drawString(18 * mm, height - 31 * mm, f"Legal Entity: {theatre.legal_name} | GSTIN: {theatre.gstin or 'N/A'}")
    c.drawString(18 * mm, height - 37 * mm, f"Support: {theatre.support_email} | {theatre.support_phone}")

    # Ticket Badge
    c.setFillColor(colors.HexColor("#e11d48"))
    c.roundRect(width - 62 * mm, height - 30 * mm, 44 * mm, 14 * mm, 3 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(width - 40 * mm, height - 25 * mm, "E-TICKET & GST")

    # Movie & Show Info Section
    y = height - 56 * mm
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 17)
    c.drawString(18 * mm, y, f"{movie.title} ({movie.certificate})")

    show_dt = show.start_time
    if show_dt.tzinfo is not None:
        show_dt = show_dt.astimezone(IST)
    show_time_str = show_dt.strftime("%d %b %Y, %I:%M %p IST")

    c.setFont("Helvetica", 11)
    c.setFillColor(colors.HexColor("#334155"))
    y -= 8 * mm
    c.drawString(18 * mm, y, f"Language & Format: {show.language} ({show.format})  |  Duration: {movie.duration_minutes} mins")
    y -= 6.5 * mm
    c.drawString(18 * mm, y, f"Screen: {screen.name} ({screen.screen_type})")
    y -= 6.5 * mm
    c.drawString(18 * mm, y, f"Showtime: {show_time_str}")
    y -= 6.5 * mm
    c.setFont("Helvetica-Bold", 12)
    c.setFillColor(colors.HexColor("#be123c"))
    c.drawString(18 * mm, y, f"Seats ({len(booking.seat_codes)}): {', '.join(booking.seat_codes)}")

    # QR Code on the right
    qr_payload = booking.qr_token or booking.booking_code
    qr_png = generate_qr_png_bytes(qr_payload)
    qr_reader = ImageReader(BytesIO(qr_png))
    c.drawImage(qr_reader, width - 64 * mm, height - 96 * mm, width=44 * mm, height=44 * mm)
    c.setFillColor(colors.HexColor("#475569"))
    c.setFont("Helvetica", 8)
    c.drawCentredString(width - 42 * mm, height - 100 * mm, f"Booking ID: {booking.booking_code}")

    # Divider
    y -= 14 * mm
    c.setStrokeColor(colors.HexColor("#cbd5e1"))
    c.line(18 * mm, y, width - 18 * mm, y)

    # Tax Invoice Section
    y -= 9 * mm
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 13)
    c.drawString(18 * mm, y, "TAX INVOICE (SAC: 999641 - Motion Picture Exhibition)")
    c.setFont("Helvetica", 10)
    c.setFillColor(colors.HexColor("#334155"))
    y -= 6.5 * mm
    c.drawString(18 * mm, y, f"Invoice No: {booking.invoice_number or booking.booking_code}   |   Customer: {customer.full_name} ({customer.email})")

    # Table Header
    y -= 10 * mm
    c.setFillColor(colors.HexColor("#f1f5f9"))
    c.rect(18 * mm, y - 2 * mm, width - 36 * mm, 8 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.setFont("Helvetica-Bold", 10)
    c.drawString(21 * mm, y, "Description")
    c.drawRightString(width - 21 * mm, y, "Amount (INR)")

    def draw_row(label: str, amt: str, bold: bool = False):
        nonlocal y
        y -= 7 * mm
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10)
        c.setFillColor(colors.HexColor("#0f172a") if bold else colors.HexColor("#334155"))
        c.drawString(21 * mm, y, label)
        c.drawRightString(width - 21 * mm, y, f"INR {amt}")

    half_ticket_gst = booking.ticket_gst_amount / 2
    half_fee_gst = booking.fee_gst_amount / 2

    draw_row(f"Ticket Base Fare ({len(booking.seat_codes)} seats)", f"{booking.base_amount:.2f}")
    if booking.discount_amount > 0:
        draw_row(f"Promo Discount ({booking.coupon_code or 'COUPON'})", f"-{booking.discount_amount:.2f}")
    draw_row("Convenience Fee", f"{booking.convenience_fee:.2f}")
    draw_row("Ticket CGST", f"{half_ticket_gst:.2f}")
    draw_row("Ticket SGST", f"{half_ticket_gst:.2f}")
    half_fee_pct = float(theatre.convenience_fee_gst_rate) / 2
    draw_row(f"Convenience Fee CGST ({half_fee_pct:g}%)", f"{half_fee_gst:.2f}")
    draw_row(f"Convenience Fee SGST ({half_fee_pct:g}%)", f"{half_fee_gst:.2f}")

    y -= 3 * mm
    c.line(18 * mm, y, width - 18 * mm, y)
    draw_row("Total Paid", f"{booking.total_amount:.2f}", bold=True)

    # Policy Footer
    y -= 16 * mm
    c.setFont("Helvetica-Bold", 9)
    c.setFillColor(colors.HexColor("#0f172a"))
    c.drawString(18 * mm, y, "Cancellation & Entry Policy:")
    y -= 5 * mm
    c.setFont("Helvetica", 8.5)
    c.setFillColor(colors.HexColor("#475569"))
    policy_lines = [
        theatre.cancellation_policy_text[:115],
        theatre.cancellation_policy_text[115:230] if len(theatre.cancellation_policy_text) > 115 else "",
        "1. QR code is valid for a single entry scan only. Duplicate entries are automatically blocked.",
        "2. Please arrive 15 minutes before showtime with a valid digital or printed e-ticket.",
    ]
    for line in policy_lines:
        if line:
            c.drawString(18 * mm, y, line)
            y -= 4.5 * mm

    c.showPage()
    c.save()
    return buf.getvalue()
