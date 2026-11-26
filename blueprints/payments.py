from datetime import date, datetime
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import login_required
from models import Member, Payment, calculate_expiry_date, db

payments_bp = Blueprint("payments", __name__, url_prefix="/payments")


@payments_bp.route("/")
@login_required
def index():
    status_filter = request.args.get("status", "All")
    mode_filter = request.args.get("mode", "All")

    q = Payment.query
    if status_filter == "Due":
        q = q.filter(Payment.status.in_(["Pending", "Partial"]))
    elif status_filter == "Collected":
        q = q.filter(Payment.status.in_(["Paid", "Partial"]))
    elif status_filter in {"Paid", "Partial", "Pending"}:
        q = q.filter_by(status=status_filter)
    if mode_filter == "Cash":
        q = q.filter(Payment.cash_paid > 0)
    elif mode_filter == "Counter UPI":
        q = q.filter(Payment.upi_paid > 0)
    elif mode_filter in {"Cash + UPI", "Pending"}:
        q = q.filter_by(payment_mode=mode_filter)

    payments = q.order_by(Payment.id.desc()).all()
    collected_rows = Payment.query.filter(Payment.status.in_(["Paid", "Partial"])).all()
    due_rows = Payment.query.filter(Payment.status.in_(["Pending", "Partial"])).all()

    cash_total = sum(float(p.cash_paid or 0) for p in collected_rows)
    upi_total = sum(float(p.upi_paid or 0) for p in collected_rows)
    total_collected = cash_total + upi_total
    pending_total = sum(
        float(p.balance_due) if float(p.balance_due or 0) > 0 else float(p.amount)
        for p in due_rows
    )

    return render_template(
        "payments.html",
        payments=payments,
        status_filter=status_filter,
        mode_filter=mode_filter,
        total_collected=total_collected,
        cash_total=cash_total,
        upi_total=upi_total,
        pending_total=pending_total,
        plan_prices=current_app.config["PLAN_PRICES"],
    )


def _resolve_mode_label(cash_val: float, upi_val: float) -> str:
    if cash_val > 0 and upi_val > 0:
        return "Cash + UPI"
    if cash_val > 0:
        return "Cash"
    if upi_val > 0:
        return "Counter UPI"
    return "Pending"


@payments_bp.route("/mark-paid/<int:member_id>", methods=["POST"])
@login_required
def mark_paid(member_id: int):
    """
    [Mark as Paid / Collect Rest] handler:
    Tracks exact Cash vs Counter UPI split even when partial & rest payments use different modes.
    """
    member = Member.query.get_or_404(member_id)
    payment_mode = request.form.get("payment_mode", "Counter UPI")
    if payment_mode not in {"Cash", "Counter UPI"}:
        payment_mode = "Counter UPI"

    plan_duration = int(request.form.get("plan_duration", member.plan_duration))
    default_amt = current_app.config["PLAN_PRICES"].get(plan_duration, 1500.00)

    total_fee_raw = request.form.get("total_fee", "").strip()
    total_fee = float(total_fee_raw) if total_fee_raw else default_amt

    amount_raw = request.form.get("amount", "").strip()
    paid_now = float(amount_raw) if amount_raw else total_fee

    promise_str = request.form.get("promise_date", "").strip()
    promise_date = (
        datetime.strptime(promise_str, "%Y-%m-%d").date() if promise_str else None
    )
    payment_id_raw = request.form.get("payment_id", "").strip()
    add_to_existing = request.form.get("add_to_existing") == "1"

    today = date.today()

    target_payment = None
    if payment_id_raw:
        target_payment = Payment.query.filter_by(
            id=int(payment_id_raw), user_id=member.id
        ).first()
    if target_payment is None:
        target_payment = (
            Payment.query.filter(
                Payment.user_id == member.id,
                Payment.status.in_(["Pending", "Partial"]),
            )
            .order_by(Payment.id.desc())
            .first()
        )

    if target_payment and add_to_existing and target_payment.status == "Partial":
        prev_total = float(target_payment.total_fee or total_fee)
        cash_val = float(target_payment.cash_paid or 0)
        upi_val = float(target_payment.upi_paid or 0)
        if payment_mode == "Cash":
            cash_val += paid_now
        else:
            upi_val += paid_now

        new_paid_total = cash_val + upi_val
        remaining = max(0.0, prev_total - new_paid_total)

        target_payment.total_fee = prev_total
        target_payment.cash_paid = cash_val
        target_payment.upi_paid = upi_val
        target_payment.amount = new_paid_total
        target_payment.balance_due = remaining
        target_payment.payment_date = today
        target_payment.payment_mode = _resolve_mode_label(cash_val, upi_val)
        target_payment.status = "Paid" if remaining <= 0 else "Partial"
        target_payment.promise_date = None if remaining <= 0 else promise_date

        db.session.commit()
        if remaining <= 0:
            flash(
                f"Rest ₹{paid_now:,.0f} ({payment_mode}) collected for {member.name}. "
                f"Total Paid: ₹{new_paid_total:,.0f} (Cash ₹{cash_val:,.0f} + UPI ₹{upi_val:,.0f}).",
                "success",
            )
        else:
            flash(
                f"₹{paid_now:,.0f} ({payment_mode}) collected for {member.name}. Remaining due: ₹{remaining:,.0f}.",
                "info",
            )
        return redirect(request.referrer or url_for("payments.index"))

    # Fresh renewal or settling a Pending / Partial current-cycle payment
    is_settling_current_cycle = (
        target_payment is not None
        and target_payment.status in ("Pending", "Partial")
        and member.expiry_date >= today
        and target_payment.next_due_date == member.expiry_date
        and member.plan_duration == plan_duration
    )
    if is_settling_current_cycle:
        new_expiry = member.expiry_date
    else:
        base_date = member.expiry_date if member.expiry_date >= today else today
        new_expiry = calculate_expiry_date(base_date, plan_duration)
    member.plan_duration = plan_duration
    member.expiry_date = new_expiry
    member.status = "Active"

    cash_val = paid_now if payment_mode == "Cash" else 0.0
    upi_val = paid_now if payment_mode == "Counter UPI" else 0.0
    remaining = max(0.0, total_fee - paid_now)
    new_status = "Paid" if remaining <= 0 else "Partial"

    if target_payment:
        target_payment.total_fee = total_fee
        target_payment.cash_paid = cash_val
        target_payment.upi_paid = upi_val
        target_payment.amount = paid_now
        target_payment.balance_due = remaining
        target_payment.payment_date = today
        target_payment.next_due_date = new_expiry
        target_payment.promise_date = promise_date if remaining > 0 else None
        target_payment.payment_mode = _resolve_mode_label(cash_val, upi_val)
        target_payment.status = new_status
    else:
        new_payment = Payment(
            user_id=member.id,
            total_fee=total_fee,
            cash_paid=cash_val,
            upi_paid=upi_val,
            amount=paid_now,
            balance_due=remaining,
            payment_date=today,
            next_due_date=new_expiry,
            promise_date=promise_date if remaining > 0 else None,
            payment_mode=_resolve_mode_label(cash_val, upi_val),
            status=new_status,
        )
        db.session.add(new_payment)

    db.session.commit()
    if remaining > 0:
        flash(
            f"Partial payment ₹{paid_now:,.0f} ({payment_mode}) recorded for {member.name}. Rest Due: ₹{remaining:,.0f}.",
            "info",
        )
    else:
        flash(
            f"Payment of ₹{paid_now:,.0f} ({payment_mode}) recorded for {member.name}. Expiry extended to {new_expiry.strftime('%d %b %Y')}.",
            "success",
        )
    return redirect(request.referrer or url_for("payments.index"))


@payments_bp.route("/revert/<int:payment_id>", methods=["POST"])
@login_required
def revert_payment(payment_id: int):
    """Undo a mistaken Paid/Partial click and revert payment back to Pending."""
    payment = Payment.query.get_or_404(payment_id)
    fee = float(payment.total_fee or payment.amount or 0)
    payment.total_fee = fee
    payment.cash_paid = 0
    payment.upi_paid = 0
    payment.amount = 0
    payment.balance_due = fee
    payment.payment_date = None
    payment.promise_date = None
    payment.payment_mode = "Pending"
    payment.status = "Pending"
    db.session.commit()
    flash(
        f"Payment for {payment.member.name} reverted to Pending (₹{fee:,.0f} due).",
        "info",
    )
    return redirect(request.referrer or url_for("payments.index"))
