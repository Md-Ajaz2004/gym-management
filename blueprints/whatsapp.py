from datetime import date, timedelta
from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required
from models import Member, WhatsAppLog, db
from services.scheduler_service import run_two_day_expiry_reminders
from services.whatsapp_service import build_renewal_message, dispatch_whatsapp_message

whatsapp_bp = Blueprint("whatsapp", __name__, url_prefix="/whatsapp")


@whatsapp_bp.route("/")
@login_required
def index():
    target_date = date.today() + timedelta(days=2)
    expiring_in_2_days = Member.query.filter(
        Member.status == "Active",
        Member.expiry_date == target_date,
    ).all()

    logs = WhatsAppLog.query.order_by(WhatsAppLog.sent_at.desc()).limit(50).all()
    provider = current_app.config.get("WHATSAPP_PROVIDER", "simulation")

    return render_template(
        "whatsapp.html",
        target_date=target_date,
        expiring_in_2_days=expiring_in_2_days,
        logs=logs,
        provider=provider,
    )


@whatsapp_bp.route("/run-now", methods=["POST"])
@login_required
def run_now():
    """Manually trigger the 08:00 AM 2-Day Prior WhatsApp Reminder job."""
    results = run_two_day_expiry_reminders(current_app._get_current_object())
    if results:
        flash(
            f"Dispatched {len(results)} automated 2-day renewal reminder(s).",
            "success",
        )
    else:
        flash(
            "No new reminders dispatched (either none expiring in 2 days or already sent today).",
            "info",
        )
    return redirect(url_for("whatsapp.index"))


@whatsapp_bp.route("/ping/<int:member_id>", methods=["POST"])
@login_required
def ping_member(member_id: int):
    """Send an immediate WhatsApp reminder via configured API & log it."""
    member = Member.query.get_or_404(member_id)
    custom_msg = request.form.get("message", "").strip()
    msg = custom_msg or build_renewal_message(member)
    log = dispatch_whatsapp_message(member, msg)
    flash(
        f"WhatsApp ping to {member.name} ({log.provider}): {log.delivery_status}",
        "success",
    )
    return redirect(request.referrer or url_for("whatsapp.index"))


@whatsapp_bp.route("/log-ping/<int:member_id>", methods=["POST"])
@login_required
def log_manual_ping(member_id: int):
    """Record a manual wa.me ping in whatsapp_logs so owner sees Sent / Resend status."""
    member = Member.query.get_or_404(member_id)
    data = request.get_json(silent=True) or {}
    msg = (data.get("message") or "").strip() or build_renewal_message(member)

    log = WhatsAppLog(
        user_id=member.id,
        phone=member.phone,
        message_body=msg,
        provider="wa.me",
        delivery_status="Sent (Manual)",
    )
    db.session.add(log)
    db.session.commit()
    return jsonify({"ok": True, "label": "Sent Today"})
