import secrets
from datetime import datetime, timedelta
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash
from models import AdminUser, OwnerConfig, db
from services.email_service import send_otp_email

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate the single gym owner using Email (or Username) and Password."""
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        identifier = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")

        owner = OwnerConfig.query.first()
        is_valid = False
        if owner:
            # Allow login with either the registered active email or username
            matches_identity = identifier in {
                (owner.email or "").lower(),
                (owner.username or "").lower(),
            }
            is_valid = matches_identity and check_password_hash(
                owner.password_hash, password
            )
            login_id = owner.username
            login_email = owner.email
        else:
            matches_identity = identifier in {
                current_app.config["ADMIN_EMAIL"].lower(),
                current_app.config["ADMIN_USERNAME"].lower(),
            }
            is_valid = (
                matches_identity
                and password == current_app.config["ADMIN_PASSWORD"]
            )
            login_id = current_app.config["ADMIN_USERNAME"]
            login_email = current_app.config["ADMIN_EMAIL"]

        if is_valid:
            login_user(AdminUser(login_id, login_email), remember=True)
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dashboard.index"))

        flash("Invalid email/username or password. Please try again.", "error")

    return render_template("login.html")


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """
    Two-step Email OTP password reset flow:
    - Step 1 (action='send_otp'): Verify owner's active email, generate a 6-digit OTP
      with a 10-minute expiry, and dispatch it via free SMTP.
    - Step 2 (action='verify_otp'): Validate the OTP hash and expiry, then update password.
    """
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))

    step = request.args.get("step", "request")
    email_prefill = request.args.get("email", "")

    if request.method == "POST":
        action = request.form.get("action", "send_otp")
        owner = OwnerConfig.query.first()
        if not owner:
            flash("Owner account is not initialized.", "error")
            return render_template("forgot_password.html", step="request")

        if action == "send_otp":
            entered_email = request.form.get("email", "").strip().lower()
            if not entered_email or entered_email != (owner.email or "").lower():
                flash("No owner account matches that email address.", "error")
                return render_template("forgot_password.html", step="request")

            # Generate a cryptographically secure 6-digit OTP valid for 10 minutes
            otp_code = f"{secrets.randbelow(900000) + 100000}"
            owner.otp_code_hash = generate_password_hash(otp_code)
            owner.otp_expires_at = datetime.utcnow() + timedelta(minutes=10)
            db.session.commit()

            ok, mode_or_err = send_otp_email(owner.email, otp_code)
            if not ok:
                flash(f"Failed to send OTP email: {mode_or_err}", "error")
                return render_template("forgot_password.html", step="request")

            if mode_or_err == "simulation":
                # Shown only when MAIL_USERNAME/MAIL_APP_PASSWORD are not yet configured in .env
                flash(
                    f"[Simulation Mode — configure Gmail SMTP in .env for real email] Your OTP is: {otp_code}",
                    "info",
                )
            else:
                flash(
                    f"A 6-digit OTP has been sent to {owner.email}. It expires in 10 minutes.",
                    "success",
                )
            return render_template(
                "forgot_password.html", step="verify", email_prefill=owner.email
            )

        if action == "verify_otp":
            otp_input = request.form.get("otp_code", "").strip()
            new_password = request.form.get("new_password", "").strip()
            confirm_password = request.form.get("confirm_password", "").strip()
            email_prefill = request.form.get("email", owner.email)

            if (
                not owner.otp_code_hash
                or not owner.otp_expires_at
                or datetime.utcnow() > owner.otp_expires_at
            ):
                flash("OTP has expired or was not requested. Please request a new OTP.", "error")
                return render_template("forgot_password.html", step="request")

            if not check_password_hash(owner.otp_code_hash, otp_input):
                flash("Invalid OTP code. Please check your email and try again.", "error")
                return render_template(
                    "forgot_password.html", step="verify", email_prefill=email_prefill
                )

            if not new_password or len(new_password) < 4:
                flash("New password must be at least 4 characters.", "error")
                return render_template(
                    "forgot_password.html", step="verify", email_prefill=email_prefill
                )

            if confirm_password and new_password != confirm_password:
                flash("New password and confirm password do not match.", "error")
                return render_template(
                    "forgot_password.html", step="verify", email_prefill=email_prefill
                )

            # Clear OTP after successful verification and save the new hashed password
            owner.password_hash = generate_password_hash(new_password)
            owner.otp_code_hash = None
            owner.otp_expires_at = None
            db.session.commit()

            flash(
                f"Password reset successful! Sign in with '{owner.email}' and your new password.",
                "success",
            )
            return redirect(url_for("auth.login"))

    return render_template(
        "forgot_password.html", step=step, email_prefill=email_prefill
    )


@auth_bp.route("/account-settings", methods=["GET", "POST"])
@login_required
def update_account():
    """Render and process the dedicated industry-style Owner Account & Security Settings page."""
    owner = OwnerConfig.query.first()
    if not owner:
        flash("Owner configuration not found.", "error")
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        new_email = request.form.get("email", "").strip().lower()
        new_username = request.form.get("username", "").strip()
        new_password = request.form.get("new_password", "").strip()
        confirm_password = request.form.get("confirm_password", "").strip()

        if new_email:
            owner.email = new_email
        if new_username:
            owner.username = new_username
        if new_password:
            if len(new_password) < 4:
                flash("Password must be at least 4 characters.", "error")
                return redirect(url_for("auth.update_account"))
            if confirm_password and new_password != confirm_password:
                flash("New password and confirm password do not match.", "error")
                return redirect(url_for("auth.update_account"))
            owner.password_hash = generate_password_hash(new_password)

        db.session.commit()
        login_user(AdminUser(owner.username, owner.email), remember=True)
        flash("Account & security settings saved successfully.", "success")
        return redirect(url_for("auth.update_account"))

    brevo_live = bool(
        current_app.config.get("BREVO_API_KEY")
        and current_app.config.get("BREVO_SENDER_EMAIL")
    )
    smtp_live = bool(
        current_app.config.get("MAIL_USERNAME")
        and current_app.config.get("MAIL_APP_PASSWORD")
    )
    email_mode = "Brevo API Live" if brevo_live else ("Gmail SMTP Live" if smtp_live else "Simulation Mode")
    db_uri = current_app.config.get("SQLALCHEMY_DATABASE_URI", "")
    db_engine = "MySQL Server" if "mysql" in db_uri.lower() else "SQLite (Local)"

    return render_template(
        "account_settings.html",
        owner=owner,
        email_mode=email_mode,
        db_engine=db_engine,
    )


@auth_bp.route("/logout")
@login_required
def logout():
    """Sign out the gym owner and clear session."""
    logout_user()
    flash("Logged out successfully.", "success")
    return redirect(url_for("auth.login"))
