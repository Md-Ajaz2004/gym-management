from datetime import date, datetime
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import login_required
from models import Attendance, Member, db

attendance_bp = Blueprint("attendance", __name__, url_prefix="/attendance")


@attendance_bp.route("/")
@login_required
def index():
    today = date.today()
    today_records = (
        Attendance.query.filter_by(date=today)
        .order_by(Attendance.check_in_time.desc())
        .all()
    )
    checked_in_ids = {r.user_id for r in today_records}
    today_map = {r.user_id: r for r in today_records}

    active_members = Member.query.filter_by(status="Active").order_by(Member.name.asc()).all()
    absentees = [m for m in active_members if m.is_absent_alert]
    absentees.sort(key=lambda m: m.days_absent, reverse=True)

    return render_template(
        "attendance.html",
        today=today,
        today_records=today_records,
        today_map=today_map,
        checked_in_ids=checked_in_ids,
        active_members=active_members,
        absentees=absentees,
    )


@attendance_bp.route("/toggle/<int:member_id>", methods=["POST"])
@login_required
def toggle_present(member_id: int):
    """1-click manual [Present] toggle button for the gym owner."""
    member = Member.query.get_or_404(member_id)
    today = date.today()
    existing = Attendance.query.filter_by(user_id=member.id, date=today).first()

    if existing:
        db.session.delete(existing)
        db.session.commit()
        flash(f"Removed today's check-in for {member.name}.", "info")
    else:
        record = Attendance(
            user_id=member.id,
            date=today,
            check_in_time=datetime.now().time().replace(microsecond=0),
            check_in_method="Manual",
        )
        db.session.add(record)
        db.session.commit()
        flash(f"{member.name} marked Present.", "success")

    return redirect(request.referrer or url_for("attendance.index"))


@attendance_bp.route("/qr-checkin", methods=["POST"])
@login_required
def qr_checkin():
    """Counter QR Code Scanner endpoint (accepts JSON or form qr_token)."""
    data = request.get_json(silent=True) or {}
    qr_token = (data.get("qr_token") or request.form.get("qr_token") or "").strip()

    if not qr_token:
        return jsonify({"ok": False, "message": "Empty QR token."}), 400

    member = Member.query.filter_by(qr_token=qr_token).first()
    if not member:
        return jsonify({"ok": False, "message": f"Invalid QR pass: {qr_token}"}), 404

    if member.status != "Active":
        return jsonify(
            {
                "ok": False,
                "message": f"{member.name}'s membership is {member.status} (expired {member.expiry_date}).",
            }
        ), 403

    today = date.today()
    existing = Attendance.query.filter_by(user_id=member.id, date=today).first()
    if existing:
        return jsonify(
            {
                "ok": True,
                "already": True,
                "message": f"{member.name} already checked in today at {existing.check_in_time.strftime('%I:%M %p')}.",
            }
        )

    now_time = datetime.now().time().replace(microsecond=0)
    record = Attendance(
        user_id=member.id,
        date=today,
        check_in_time=now_time,
        check_in_method="QR",
    )
    db.session.add(record)
    db.session.commit()

    present_count = Attendance.query.filter_by(date=today).count()
    active_count = Member.query.filter_by(status="Active").count()

    return jsonify(
        {
            "ok": True,
            "already": False,
            "member_id": member.id,
            "member": member.name,
            "time": now_time.strftime("%I:%M %p"),
            "present_count": present_count,
            "absent_count": max(0, active_count - present_count),
            "message": f"Welcome {member.name}! QR Check-in recorded at {now_time.strftime('%I:%M %p')}.",
        }
    )
