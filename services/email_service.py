import smtplib
from email.message import EmailMessage
from flask import current_app


def send_otp_email(recipient_email: str, otp_code: str) -> tuple[bool, str]:
    """
    Send a 6-digit password reset OTP to the owner's active email address
    using free SMTP (e.g. Gmail App Password).

    Returns (success, mode_or_error):
    - (True, "smtp") when dispatched via live SMTP server
    - (True, "simulation") when SMTP credentials are not configured yet
    - (False, error_message) when SMTP delivery fails
    """
    gym_name = current_app.config.get("GYM_NAME", "IRONFORGE FITNESS")
    mail_server = current_app.config.get("MAIL_SERVER", "smtp.gmail.com")
    mail_port = int(current_app.config.get("MAIL_PORT", 587))
    mail_user = current_app.config.get("MAIL_USERNAME", "").strip()
    mail_pass = current_app.config.get("MAIL_APP_PASSWORD", "").replace(" ", "").strip()

    # Allow local developer testing even before Gmail SMTP credentials are set in .env
    if not mail_user or not mail_pass:
        return True, "simulation"

    msg = EmailMessage()
    # Set the sender display name to the configured Gym Name (e.g. IRONFORGE FITNESS)
    msg["From"] = f"{gym_name} <{mail_user}>"
    msg["To"] = recipient_email
    msg["Subject"] = f"{gym_name} — Password Reset OTP"

    msg.set_content(
        f"Hello,\n\n"
        f"Your password reset OTP for the {gym_name} Owner Admin Portal is:\n\n"
        f"    {otp_code}\n\n"
        f"This OTP is valid for 10 minutes. Do not share it with anyone.\n\n"
        f"Regards,\n{gym_name}"
    )

    try:
        with smtplib.SMTP(mail_server, mail_port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.login(mail_user, mail_pass)
            server.send_message(msg)
        return True, "smtp"
    except Exception as exc:
        return False, str(exc)
