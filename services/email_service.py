import smtplib
from email.message import EmailMessage
import requests
from flask import current_app


def send_otp_email(recipient_email: str, otp_code: str) -> tuple[bool, str]:
    """
    Send a 6-digit password reset OTP to the owner's active email address.

    Delivery priority:
    1. Brevo HTTPS API (works on PythonAnywhere Free Tier over port 443).
    2. Gmail / Standard SMTP (works on local PC and VPS servers).
    3. Simulation mode (when neither is configured yet).
    """
    gym_name = current_app.config.get("GYM_NAME", "IRONFORGE FITNESS")
    brevo_key = current_app.config.get("BREVO_API_KEY", "").strip()
    brevo_sender = current_app.config.get("BREVO_SENDER_EMAIL", "").strip()

    plain_body = (
        f"Hello,\n\n"
        f"Your password reset OTP for the {gym_name} Owner Admin Portal is:\n\n"
        f"    {otp_code}\n\n"
        f"This OTP is valid for 10 minutes. Do not share it with anyone.\n\n"
        f"Regards,\n{gym_name}"
    )

    # 1. Brevo HTTPS API (recommended for PythonAnywhere Free Plan)
    if brevo_key and brevo_sender:
        url = "https://api.brevo.com/v3/smtp/email"
        headers = {
            "accept": "application/json",
            "api-key": brevo_key,
            "content-type": "application/json",
        }
        payload = {
            "sender": {"name": gym_name, "email": brevo_sender},
            "to": [{"email": recipient_email}],
            "subject": f"{gym_name} — Password Reset OTP",
            "textContent": plain_body,
        }
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            if resp.ok:
                return True, "brevo"
            return False, f"Brevo API error ({resp.status_code}): {resp.text[:160]}"
        except requests.RequestException as exc:
            return False, str(exc)

    # 2. Standard SMTP (Gmail App Password)
    mail_server = current_app.config.get("MAIL_SERVER", "smtp.gmail.com")
    mail_port = int(current_app.config.get("MAIL_PORT", 587))
    mail_user = current_app.config.get("MAIL_USERNAME", "").strip()
    mail_pass = current_app.config.get("MAIL_APP_PASSWORD", "").replace(" ", "").strip()

    if not mail_user or not mail_pass:
        return True, "simulation"

    msg = EmailMessage()
    msg["From"] = f"{gym_name} <{mail_user}>"
    msg["To"] = recipient_email
    msg["Subject"] = f"{gym_name} — Password Reset OTP"
    msg.set_content(plain_body)

    try:
        with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.login(mail_user, mail_pass)
            server.send_message(msg)
        return True, "smtp"
    except Exception as exc:
        return False, str(exc)
