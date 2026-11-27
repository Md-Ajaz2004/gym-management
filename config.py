import os
from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "ironforge-gym-owner-secret-2026")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(BASE_DIR, 'gym_management.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Single-owner Admin Credentials & Email OTP Settings
    ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@gym.local")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "gym@2026")
    RECOVERY_PIN = os.environ.get("RECOVERY_PIN", "202699")
    GYM_NAME = os.environ.get("GYM_NAME", "IRONFORGE FITNESS")

    # Free Email OTP Configuration:
    # 1. Brevo HTTPS API (Recommended for PythonAnywhere Free Tier - 300 emails/day free)
    # 2. Gmail SMTP App Password (For local PC or VPS)
    BREVO_API_KEY = os.environ.get("BREVO_API_KEY", "").strip()
    BREVO_SENDER_EMAIL = os.environ.get("BREVO_SENDER_EMAIL", "").strip()
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", 587))
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
    MAIL_APP_PASSWORD = os.environ.get("MAIL_APP_PASSWORD", "")

    # WhatsApp Automation Config
    WHATSAPP_PROVIDER = os.environ.get("WHATSAPP_PROVIDER", "simulation").lower()
    META_WA_TOKEN = os.environ.get("META_WA_TOKEN", "")
    META_WA_PHONE_NUMBER_ID = os.environ.get("META_WA_PHONE_NUMBER_ID", "")
    META_WA_TEMPLATE_NAME = os.environ.get(
        "META_WA_TEMPLATE_NAME", "membership_renewal_reminder"
    )
    TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
    TWILIO_WHATSAPP_FROM = os.environ.get(
        "TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886"
    )

    # Plan Pricing Defaults (INR)
    PLAN_PRICES = {
        1: 1500.00,
        3: 4000.00,
        6: 7500.00,
        12: 14000.00,
    }
