import logging
import smtplib
from email.message import EmailMessage
from typing import Optional
import httpx

from app.core.config import get_settings

logger = logging.getLogger("cinewave.notifications")


class NotificationDeliveryError(Exception):
    pass


def send_email(
    to_email: str,
    subject: str,
    html_body: str,
    attachment_bytes: Optional[bytes] = None,
    attachment_filename: Optional[str] = None,
) -> bool:
    settings = get_settings()
    if not settings.is_smtp_configured:
        raise NotificationDeliveryError(
            "SMTP email provider is not configured. Set SMTP_HOST, SMTP_USER, and SMTP_PASSWORD."
        )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{settings.SMTP_FROM_EMAIL}>"
    msg["To"] = to_email
    msg.set_content("Please view this email in an HTML-capable client.")
    msg.add_alternative(html_body, subtype="html")

    if attachment_bytes and attachment_filename:
        msg.add_attachment(
            attachment_bytes,
            maintype="application",
            subtype="pdf",
            filename=attachment_filename,
        )

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as server:
        if settings.SMTP_USE_TLS:
            server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.send_message(msg)
    return True


def send_sms(phone: str, message: str, template_id: Optional[str] = None, otp_code: Optional[str] = None) -> bool:
    settings = get_settings()
    if not settings.is_sms_configured:
        raise NotificationDeliveryError(
            "SMS provider is not configured. Set MSG91_AUTH_KEY or Twilio credentials."
        )

    clean_phone = phone.strip().replace(" ", "")
    if len(clean_phone) == 10 and clean_phone.isdigit():
        clean_phone = f"+91{clean_phone}"

    if settings.SMS_PROVIDER == "msg91":
        mobile_no = clean_phone.lstrip("+")
        if otp_code and (template_id or settings.MSG91_OTP_TEMPLATE_ID):
            resp = httpx.post(
                "https://control.msg91.com/api/v5/otp",
                headers={"authkey": settings.MSG91_AUTH_KEY, "Content-Type": "application/json"},
                json={
                    "template_id": template_id or settings.MSG91_OTP_TEMPLATE_ID,
                    "mobile": mobile_no,
                    "otp": otp_code,
                },
                timeout=10.0,
            )
            resp.raise_for_status()
            return True

        resp = httpx.post(
            "https://control.msg91.com/api/v5/flow/",
            headers={"authkey": settings.MSG91_AUTH_KEY, "Content-Type": "application/json"},
            json={
                "template_id": template_id or settings.MSG91_BOOKING_TEMPLATE_ID,
                "sender": settings.MSG91_SENDER_ID,
                "short_url": "0",
                "mobiles": mobile_no,
                "message": message,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        return True

    if settings.SMS_PROVIDER == "twilio":
        url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
        resp = httpx.post(
            url,
            auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            data={
                "From": settings.TWILIO_FROM_NUMBER,
                "To": clean_phone,
                "Body": message,
            },
            timeout=10.0,
        )
        resp.raise_for_status()
        return True

    raise NotificationDeliveryError(f"Unsupported SMS provider: {settings.SMS_PROVIDER}")


def send_otp_message(channel: str, target: str, code: str, purpose: str) -> dict:
    label = "Verification" if purpose == "verify_account" else "Password Reset"
    if channel == "email":
        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 520px; margin: auto; padding: 24px; background: #0d0f17; color: #f8fafc; border-radius: 12px;">
          <h2 style="color: #e11d48; margin-top: 0;">CineWave {label} Code</h2>
          <p>Use the one-time password below to complete your request. It expires in 10 minutes.</p>
          <div style="font-size: 32px; font-weight: bold; letter-spacing: 8px; padding: 16px; background: #151926; text-align: center; border-radius: 8px; color: #fbbf24;">
            {code}
          </div>
          <p style="font-size: 12px; color: #94a3b8; margin-top: 16px;">If you did not request this code, please ignore this email.</p>
        </div>
        """
        send_email(target, f"CineWave {label} OTP: {code}", html)
        return {"delivered": True, "channel": "email"}

    sms_text = f"Your CineWave {label} OTP is {code}. Valid for 10 minutes. Do not share this code."
    send_sms(target, sms_text, otp_code=code)
    return {"delivered": True, "channel": "sms"}


def dispatch_booking_confirmation(
    to_email: str,
    to_phone: Optional[str],
    customer_name: str,
    theatre_name: str,
    movie_title: str,
    screen_name: str,
    show_time_str: str,
    seat_codes: list,
    booking_code: str,
    total_amount: str,
    pdf_bytes: bytes,
) -> dict:
    results = {"email_sent": False, "sms_sent": False, "errors": []}
    seats_str = ", ".join(seat_codes)

    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: auto; padding: 24px; background: #0d0f17; color: #f8fafc; border-radius: 12px;">
      <h2 style="color: #e11d48; margin: 0 0 8px 0;">Booking Confirmed — {theatre_name}</h2>
      <p style="color: #cbd5e1;">Hi {customer_name}, your movie tickets are confirmed. Present the attached PDF QR ticket at the theatre entrance.</p>
      <div style="background: #151926; padding: 16px; border-radius: 8px; margin: 16px 0;">
        <p style="margin: 4px 0;"><strong>Booking ID:</strong> {booking_code}</p>
        <p style="margin: 4px 0;"><strong>Movie:</strong> {movie_title}</p>
        <p style="margin: 4px 0;"><strong>Screen:</strong> {screen_name}</p>
        <p style="margin: 4px 0;"><strong>Showtime:</strong> {show_time_str}</p>
        <p style="margin: 4px 0;"><strong>Seats:</strong> {seats_str}</p>
        <p style="margin: 4px 0;"><strong>Total Paid (incl. GST):</strong> INR {total_amount}</p>
      </div>
      <p style="font-size: 12px; color: #94a3b8;">Your GST Tax Invoice & QR e-Ticket PDF is attached.</p>
    </div>
    """

    try:
        send_email(
            to_email=to_email,
            subject=f"Tickets Confirmed: {movie_title} ({booking_code})",
            html_body=html,
            attachment_bytes=pdf_bytes,
            attachment_filename=f"{booking_code}-ticket.pdf",
        )
        results["email_sent"] = True
    except Exception as exc:
        logger.warning("Email confirmation failed for %s: %s", booking_code, exc)
        results["errors"].append(f"email: {exc}")

    if to_phone:
        try:
            send_sms(
                to_phone,
                f"CineWave: Booking {booking_code} confirmed for {movie_title} at {theatre_name} ({show_time_str}). Seats: {seats_str}. Total: Rs.{total_amount}.",
            )
            results["sms_sent"] = True
        except Exception as exc:
            logger.warning("SMS confirmation failed for %s: %s", booking_code, exc)
            results["errors"].append(f"sms: {exc}")

    return results
