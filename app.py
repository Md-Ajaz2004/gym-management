import os
from flask import Flask
from flask_login import LoginManager
from config import Config
from models import AdminUser, OwnerConfig, db
from werkzeug.security import generate_password_hash
from blueprints.auth import auth_bp
from blueprints.dashboard import dashboard_bp
from blueprints.members import members_bp
from blueprints.attendance import attendance_bp
from blueprints.payments import payments_bp
from blueprints.whatsapp import whatsapp_bp
from seed import seed_initial_data
from services.scheduler_service import init_scheduler, sync_expired_memberships


def ensure_payment_columns() -> None:
    """Safely add partial-payment columns to existing databases without data loss."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    if "payments" not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns("payments")}
    with db.engine.begin() as conn:
        if "total_fee" not in existing_cols:
            conn.execute(text("ALTER TABLE payments ADD COLUMN total_fee NUMERIC(10, 2) DEFAULT 0"))
            conn.execute(text("UPDATE payments SET total_fee = amount WHERE total_fee = 0 OR total_fee IS NULL"))
        if "balance_due" not in existing_cols:
            conn.execute(text("ALTER TABLE payments ADD COLUMN balance_due NUMERIC(10, 2) DEFAULT 0"))
            conn.execute(text("UPDATE payments SET balance_due = amount WHERE status = 'Pending'"))
        if "promise_date" not in existing_cols:
            conn.execute(text("ALTER TABLE payments ADD COLUMN promise_date DATE"))
        if "cash_paid" not in existing_cols:
            conn.execute(text("ALTER TABLE payments ADD COLUMN cash_paid NUMERIC(10, 2) DEFAULT 0"))
            conn.execute(text("UPDATE payments SET cash_paid = amount WHERE payment_mode = 'Cash'"))
        if "upi_paid" not in existing_cols:
            conn.execute(text("ALTER TABLE payments ADD COLUMN upi_paid NUMERIC(10, 2) DEFAULT 0"))
            conn.execute(text("UPDATE payments SET upi_paid = amount WHERE payment_mode = 'Counter UPI'"))


def ensure_owner_columns() -> None:
    """Safely add email and OTP columns to existing owner_config table without data loss."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    if "owner_config" not in inspector.get_table_names():
        return
    existing_cols = {col["name"] for col in inspector.get_columns("owner_config")}
    with db.engine.begin() as conn:
        if "email" not in existing_cols:
            conn.execute(text("ALTER TABLE owner_config ADD COLUMN email VARCHAR(120) DEFAULT 'admin@gym.local'"))
        if "otp_code_hash" not in existing_cols:
            conn.execute(text("ALTER TABLE owner_config ADD COLUMN otp_code_hash VARCHAR(255)"))
        if "otp_expires_at" not in existing_cols:
            conn.execute(text("ALTER TABLE owner_config ADD COLUMN otp_expires_at DATETIME"))


def create_app() -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)

    db.init_app(app)

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        owner = OwnerConfig.query.first()
        if owner and user_id == owner.username:
            return AdminUser(owner.username, owner.email)
        if user_id == app.config["ADMIN_USERNAME"]:
            return AdminUser(user_id, app.config["ADMIN_EMAIL"])
        return None

    @app.context_processor
    def inject_globals():
        from datetime import date
        return {
            "gym_name": app.config["GYM_NAME"],
            "wa_provider": app.config["WHATSAPP_PROVIDER"],
            "today_iso": date.today().isoformat(),
        }

    # Register Modular Blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(members_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(payments_bp)
    app.register_blueprint(whatsapp_bp)

    with app.app_context():
        db.create_all()
        ensure_payment_columns()
        ensure_owner_columns()
        if OwnerConfig.query.first() is None:
            db.session.add(
                OwnerConfig(
                    username=app.config["ADMIN_USERNAME"],
                    email=app.config["ADMIN_EMAIL"],
                    password_hash=generate_password_hash(app.config["ADMIN_PASSWORD"]),
                    recovery_pin=app.config["RECOVERY_PIN"],
                )
            )
            db.session.commit()
        seed_initial_data()
        sync_expired_memberships(app)

    # Avoid starting duplicate APScheduler threads under Flask's reloader or PythonAnywhere uWSGI
    is_pythonanywhere = bool(os.environ.get("PYTHONANYWHERE_DOMAIN"))
    if not is_pythonanywhere and (not app.debug or os.environ.get("WERKZEUG_RUN_MAIN") == "true"):
        init_scheduler(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
