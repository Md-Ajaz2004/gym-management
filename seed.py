from datetime import date, time, timedelta
from models import Attendance, Member, Payment, db, generate_qr_token


def seed_initial_data() -> None:
    """Populate realistic gym data on first run so the dashboard is immediately actionable."""
    if Member.query.first() is not None:
        return

    today = date.today()

    sample_members = [
        # Expiring in exactly 2 days (triggers 2-day WhatsApp automation)
        {
            "name": "Aarav Sharma",
            "phone": "9876543210",
            "joining_date": today - timedelta(days=28),
            "plan_duration": 1,
            "expiry_date": today + timedelta(days=2),
            "status": "Active",
            "payment_status": "Pending",
            "payment_mode": "Pending",
            "amount": 1500.00,
            "last_seen_days_ago": 0,
            "method": "QR",
        },
        {
            "name": "Rohan Verma",
            "phone": "9811223344",
            "joining_date": today - timedelta(days=88),
            "plan_duration": 3,
            "expiry_date": today + timedelta(days=2),
            "status": "Active",
            "payment_status": "Pending",
            "payment_mode": "Pending",
            "amount": 4000.00,
            "last_seen_days_ago": 1,
            "method": "Manual",
        },
        # 5-7+ Days Absentees (triggers Red Alert Badge)
        {
            "name": "Vikram Singh",
            "phone": "9988776655",
            "joining_date": today - timedelta(days=45),
            "plan_duration": 3,
            "expiry_date": today + timedelta(days=45),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Counter UPI",
            "amount": 4000.00,
            "last_seen_days_ago": 7,
            "method": "QR",
        },
        {
            "name": "Kabir Mehta",
            "phone": "9765432109",
            "joining_date": today - timedelta(days=60),
            "plan_duration": 6,
            "expiry_date": today + timedelta(days=120),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Cash",
            "amount": 7500.00,
            "last_seen_days_ago": 6,
            "method": "Manual",
        },
        {
            "name": "Sneha Kapoor",
            "phone": "9123456780",
            "joining_date": today - timedelta(days=35),
            "plan_duration": 3,
            "expiry_date": today + timedelta(days=55),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Counter UPI",
            "amount": 4000.00,
            "last_seen_days_ago": 9,
            "method": "QR",
        },
        # New Joins (this week) + Checked in today
        {
            "name": "Arjun Nair",
            "phone": "9898989898",
            "joining_date": today - timedelta(days=2),
            "plan_duration": 12,
            "expiry_date": today + timedelta(days=363),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Counter UPI",
            "amount": 14000.00,
            "last_seen_days_ago": 0,
            "method": "QR",
        },
        {
            "name": "Priya Patel",
            "phone": "9712345678",
            "joining_date": today - timedelta(days=4),
            "plan_duration": 6,
            "expiry_date": today + timedelta(days=176),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Cash",
            "amount": 7500.00,
            "last_seen_days_ago": 0,
            "method": "QR",
        },
        {
            "name": "Devansh Joshi",
            "phone": "9654321098",
            "joining_date": today,
            "plan_duration": 1,
            "expiry_date": today + timedelta(days=30),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Counter UPI",
            "amount": 1500.00,
            "last_seen_days_ago": 0,
            "method": "Manual",
        },
        # Overdue / Defaulter
        {
            "name": "Mohit Chauhan",
            "phone": "9543210987",
            "joining_date": today - timedelta(days=34),
            "plan_duration": 1,
            "expiry_date": today - timedelta(days=4),
            "status": "Expired",
            "payment_status": "Pending",
            "payment_mode": "Pending",
            "amount": 1500.00,
            "last_seen_days_ago": 5,
            "method": "Manual",
        },
        {
            "name": "Ananya Iyer",
            "phone": "9432109876",
            "joining_date": today - timedelta(days=20),
            "plan_duration": 3,
            "expiry_date": today + timedelta(days=70),
            "status": "Active",
            "payment_status": "Paid",
            "payment_mode": "Counter UPI",
            "amount": 4000.00,
            "last_seen_days_ago": 0,
            "method": "QR",
        },
    ]

    for idx, item in enumerate(sample_members):
        member = Member(
            name=item["name"],
            phone=item["phone"],
            joining_date=item["joining_date"],
            plan_duration=item["plan_duration"],
            expiry_date=item["expiry_date"],
            status=item["status"],
            qr_token=generate_qr_token(),
        )
        db.session.add(member)
        db.session.flush()

        is_paid = item["payment_status"] == "Paid"
        payment = Payment(
            user_id=member.id,
            total_fee=item["amount"],
            amount=item["amount"] if is_paid else 0,
            cash_paid=item["amount"] if (is_paid and item["payment_mode"] == "Cash") else 0,
            upi_paid=item["amount"] if (is_paid and item["payment_mode"] == "Counter UPI") else 0,
            balance_due=0 if is_paid else item["amount"],
            payment_date=item["joining_date"] if is_paid else None,
            next_due_date=item["expiry_date"],
            payment_mode=item["payment_mode"],
            status=item["payment_status"],
        )
        db.session.add(payment)

        # Add attendance history for the last 7 days so Chart.js looks rich
        last_seen = item["last_seen_days_ago"]
        if last_seen == 0:
            # Checked in today + a couple earlier days
            for offset in [0, 1, 3, 5]:
                att_date = today - timedelta(days=offset)
                if att_date >= member.joining_date:
                    db.session.add(
                        Attendance(
                            user_id=member.id,
                            date=att_date,
                            check_in_time=time(6 + (idx % 3), 15 + (idx * 5) % 40),
                            check_in_method=item["method"],
                        )
                    )
        else:
            att_date = today - timedelta(days=last_seen)
            db.session.add(
                Attendance(
                    user_id=member.id,
                    date=att_date,
                    check_in_time=time(7, 10),
                    check_in_method=item["method"],
                )
            )

    db.session.commit()
