from datetime import date, timedelta
from flask import Blueprint, current_app, render_template
from flask_login import login_required
from models import Attendance, Member, Payment, db

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    today = date.today()
    cycle_start = today - timedelta(days=7)

    all_members = Member.query.order_by(Member.id.desc()).all()
    active_members = [m for m in all_members if m.status == "Active"]

    # 1. Today's Attendance
    today_checkins = Attendance.query.filter_by(date=today).all()
    checked_in_ids = {a.user_id for a in today_checkins}
    present_today = [m for m in active_members if m.id in checked_in_ids]
    absent_today = [m for m in active_members if m.id not in checked_in_ids]

    # 2. Defaulters / Due Payments (Pending or Partial balance due, or expired/expiring within 3 days)
    due_payments = Payment.query.filter(Payment.status.in_(["Pending", "Partial"])).all()
    pending_user_ids = {p.user_id for p in due_payments}
    defaulters = [
        m
        for m in all_members
        if m.id in pending_user_ids
        or m.status == "Expired"
        or (m.status == "Active" and m.days_until_expiry <= 3)
    ]

    # 3. New Joins (last 7 days)
    new_joins = [m for m in all_members if m.joining_date >= cycle_start]

    # 4. 5-7+ Days Absentees / Dropouts
    absentees = [m for m in active_members if m.is_absent_alert]
    absentees.sort(key=lambda m: m.days_absent, reverse=True)

    # 5. Expiring in exactly 2 days (WhatsApp Automation targets)
    expiring_2_days = [
        m for m in active_members if m.expiry_date == today + timedelta(days=2)
    ]

    # 6. Revenue metrics (exact Cash vs Counter UPI split across full & partial payments)
    paid_payments = Payment.query.filter(Payment.status.in_(["Paid", "Partial"])).all()
    cash_revenue = sum(float(p.cash_paid or 0) for p in paid_payments)
    upi_revenue = sum(float(p.upi_paid or 0) for p in paid_payments)
    total_revenue = cash_revenue + upi_revenue

    # Chart.js: Last 7 days attendance trend
    att_labels = []
    att_counts = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        att_labels.append(d.strftime("%a %d"))
        att_counts.append(Attendance.query.filter_by(date=d).count())

    # Chart.js: Revenue by Plan Duration (1M, 3M, 6M, 12M)
    plan_labels = ["1 Month", "3 Months", "6 Months", "12 Months"]
    plan_values = []
    for months in [1, 3, 6, 12]:
        rev = sum(
            float(p.amount)
            for p in paid_payments
            if p.member and p.member.plan_duration == months
        )
        plan_values.append(rev)

    return render_template(
        "dashboard.html",
        today=today,
        total_members=len(all_members),
        total_active=len(active_members),
        today_attendance_count=len(today_checkins),
        present_today=present_today,
        absent_today=absent_today,
        checked_in_ids=checked_in_ids,
        defaulters=defaulters,
        new_joins=new_joins,
        absentees=absentees,
        expiring_2_days=expiring_2_days,
        total_revenue=total_revenue,
        cash_revenue=cash_revenue,
        upi_revenue=upi_revenue,
        active_members=active_members,
        att_labels=att_labels,
        att_counts=att_counts,
        plan_labels=plan_labels,
        plan_values=plan_values,
        plan_prices=current_app.config["PLAN_PRICES"],
    )
