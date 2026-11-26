from datetime import date, datetime
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from models import Member, Payment, calculate_expiry_date, db, generate_qr_token

members_bp = Blueprint("members", __name__, url_prefix="/members")


@members_bp.route("/")
@login_required
def list_members():
    status_filter = request.args.get("status", "All")
    query = request.args.get("q", "").strip()

    members_q = Member.query
    if status_filter in {"Active", "Expired", "Inactive"}:
        members_q = members_q.filter_by(status=status_filter)
    if query:
        like_q = f"%{query}%"
        members_q = members_q.filter(
            db.or_(Member.name.ilike(like_q), Member.phone.ilike(like_q))
        )

    members = members_q.order_by(Member.id.desc()).all()
    return render_template(
        "members.html",
        members=members,
        status_filter=status_filter,
        query=query,
        plan_prices=current_app.config["PLAN_PRICES"],
        today=date.today().isoformat(),
    )


@members_bp.route("/add", methods=["POST"])
@login_required
def add_member():
    name = request.form.get("name", "").strip()
    phone = request.form.get("phone", "").strip()
    plan_duration = int(request.form.get("plan_duration", 1))
    joining_str = request.form.get("joining_date", date.today().isoformat())
    payment_status = request.form.get("payment_status", "Paid")
    payment_mode = request.form.get("payment_mode", "Counter UPI")
    total_fee_raw = request.form.get("total_fee", "").strip()
    amount_raw = request.form.get("amount", "").strip()
    promise_str = request.form.get("promise_date", "").strip()

    if not name or not phone:
        flash("Member name and phone number are required.", "error")
        return redirect(request.referrer or url_for("members.list_members"))

    joining_date = datetime.strptime(joining_str, "%Y-%m-%d").date()
    expiry_date = calculate_expiry_date(joining_date, plan_duration)
    default_price = current_app.config["PLAN_PRICES"].get(plan_duration, 1500.00)
    total_fee = float(total_fee_raw) if total_fee_raw else default_price
    paid_now = float(amount_raw) if amount_raw else (0.0 if payment_status == "Pending" else total_fee)
    promise_date = datetime.strptime(promise_str, "%Y-%m-%d").date() if promise_str else None

    if payment_status == "Pending" or paid_now <= 0:
        final_status = "Pending"
        paid_now = 0.0
        balance_due = total_fee
        final_mode = "Pending"
        pay_date = None
    elif paid_now < total_fee:
        final_status = "Partial"
        balance_due = total_fee - paid_now
        final_mode = payment_mode
        pay_date = joining_date
    else:
        final_status = "Paid"
        balance_due = 0.0
        final_mode = payment_mode
        pay_date = joining_date

    member = Member(
        name=name,
        phone=phone,
        joining_date=joining_date,
        plan_duration=plan_duration,
        expiry_date=expiry_date,
        status="Active",
        qr_token=generate_qr_token(),
    )
    db.session.add(member)
    db.session.flush()

    cash_paid = paid_now if (final_status != "Pending" and payment_mode == "Cash") else 0.0
    upi_paid = paid_now if (final_status != "Pending" and payment_mode == "Counter UPI") else 0.0

    payment = Payment(
        user_id=member.id,
        total_fee=total_fee,
        amount=paid_now,
        cash_paid=cash_paid,
        upi_paid=upi_paid,
        balance_due=balance_due,
        payment_date=pay_date,
        next_due_date=expiry_date,
        promise_date=promise_date if balance_due > 0 else None,
        payment_mode=final_mode,
        status=final_status,
    )
    db.session.add(payment)
    db.session.commit()

    flash(
        f"Member {member.name} added ({plan_duration}M plan, expires {expiry_date.strftime('%d %b %Y')}).",
        "success",
    )
    return redirect(request.referrer or url_for("members.list_members"))


@members_bp.route("/<int:member_id>/status", methods=["POST"])
@login_required
def update_status(member_id: int):
    member = Member.query.get_or_404(member_id)
    new_status = request.form.get("status", "Active")
    if new_status in {"Active", "Inactive", "Expired"}:
        member.status = new_status
        db.session.commit()
        flash(f"{member.name} status updated to {new_status}.", "success")
    return redirect(request.referrer or url_for("members.list_members"))
