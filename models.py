import uuid
from datetime import date, datetime
from dateutil.relativedelta import relativedelta
from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class AdminUser(UserMixin):
    """Single-owner admin user for Flask-Login session management."""

    def __init__(self, username: str, email: str = ""):
        self.id = username
        self.username = username
        self.email = email


class OwnerConfig(db.Model):
    """Stores single-owner login credentials, active email, and OTP reset state."""

    __tablename__ = "owner_config"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    username = db.Column(db.String(64), nullable=False, default="admin")
    email = db.Column(db.String(120), nullable=False, default="admin@gym.local")
    password_hash = db.Column(db.String(255), nullable=False)
    recovery_pin = db.Column(db.String(64), nullable=False, default="202699")
    otp_code_hash = db.Column(db.String(255), nullable=True)
    otp_expires_at = db.Column(db.DateTime, nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


def calculate_expiry_date(start_date: date, plan_months: int) -> date:
    """Auto-calculate membership expiry date from start_date and plan_duration."""
    return start_date + relativedelta(months=int(plan_months))


def generate_qr_token() -> str:
    """Generate a compact unique QR token for counter check-in."""
    return f"GYM-{uuid.uuid4().hex[:10].upper()}"


class Member(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(100), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    joining_date = db.Column(db.Date, nullable=False, default=date.today)
    plan_duration = db.Column(db.Integer, nullable=False, default=1)
    expiry_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Active")
    qr_token = db.Column(db.String(64), unique=True, nullable=False, default=generate_qr_token)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    payments = db.relationship(
        "Payment",
        backref="member",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Payment.id.desc()",
    )
    attendance_records = db.relationship(
        "Attendance",
        backref="member",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="Attendance.date.desc()",
    )
    whatsapp_logs = db.relationship(
        "WhatsAppLog",
        backref="member",
        lazy=True,
        cascade="all, delete-orphan",
        order_by="WhatsAppLog.sent_at.desc()",
    )

    @property
    def days_until_expiry(self) -> int:
        return (self.expiry_date - date.today()).days

    @property
    def last_attendance_date(self):
        if not self.attendance_records:
            return None
        return self.attendance_records[0].date

    @property
    def days_absent(self) -> int:
        last_date = self.last_attendance_date
        if last_date is None:
            return (date.today() - self.joining_date).days
        return (date.today() - last_date).days

    @property
    def is_absent_alert(self) -> bool:
        """Flag active members absent for 5 or more days."""
        return self.status == "Active" and self.days_absent >= 5

    @property
    def latest_payment(self):
        return self.payments[0] if self.payments else None

    @property
    def wa_phone(self) -> str:
        digits = "".join(ch for ch in self.phone if ch.isdigit())
        if len(digits) == 10:
            return f"91{digits}"
        return digits

    @property
    def last_wa_log(self):
        return self.whatsapp_logs[0] if self.whatsapp_logs else None

    @property
    def days_since_last_wa(self):
        if not self.last_wa_log:
            return None
        return (date.today() - self.last_wa_log.sent_at.date()).days


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    total_fee = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    cash_paid = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    upi_paid = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    balance_due = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    payment_date = db.Column(db.Date, nullable=True)
    next_due_date = db.Column(db.Date, nullable=False)
    promise_date = db.Column(db.Date, nullable=True)
    payment_mode = db.Column(db.String(20), nullable=False, default="Pending")
    status = db.Column(db.String(20), nullable=False, default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Attendance(db.Model):
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    check_in_time = db.Column(db.Time, nullable=False)
    check_in_method = db.Column(db.String(20), nullable=False, default="Manual")

    __table_args__ = (
        db.UniqueConstraint("user_id", "date", name="uq_user_date"),
    )


class WhatsAppLog(db.Model):
    __tablename__ = "whatsapp_logs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    phone = db.Column(db.String(15), nullable=False)
    message_body = db.Column(db.Text, nullable=False)
    provider = db.Column(db.String(32), nullable=False, default="simulation")
    delivery_status = db.Column(db.String(32), nullable=False, default="Simulated")
    sent_at = db.Column(db.DateTime, default=datetime.utcnow)
