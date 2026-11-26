from datetime import date, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from models import Member, WhatsAppLog, db
from services.whatsapp_service import build_renewal_message, dispatch_whatsapp_message

scheduler = BackgroundScheduler(daemon=True)


def run_two_day_expiry_reminders(app) -> list[dict]:
    """
    SRS Step 3 & 4:
    Daily at 08:00 AM, query records where expiry_date = CURRENT_DATE + INTERVAL 2 DAY
    and dispatch automated WhatsApp reminders.
    """
    results = []
    with app.app_context():
        target_date = date.today() + timedelta(days=2)
        expiring_members = Member.query.filter(
            Member.status == "Active",
            Member.expiry_date == target_date,
        ).all()

        for member in expiring_members:
            # Avoid duplicate automated dispatch on the same day
            already_sent_today = WhatsAppLog.query.filter(
                WhatsAppLog.user_id == member.id,
                db.func.date(WhatsAppLog.sent_at) == date.today(),
            ).first()
            if already_sent_today:
                continue

            msg = build_renewal_message(member)
            log = dispatch_whatsapp_message(member, msg)
            results.append(
                {
                    "member": member.name,
                    "phone": member.phone,
                    "status": log.delivery_status,
                }
            )
    return results


def sync_expired_memberships(app) -> int:
    """Mark active members whose expiry_date has passed as Expired."""
    with app.app_context():
        expired = Member.query.filter(
            Member.status == "Active",
            Member.expiry_date < date.today(),
        ).all()
        for m in expired:
            m.status = "Expired"
        db.session.commit()
        return len(expired)


def init_scheduler(app) -> None:
    """Initialize APScheduler for daily 08:00 AM WhatsApp reminder cron."""
    if scheduler.running:
        return

    scheduler.add_job(
        func=run_two_day_expiry_reminders,
        args=[app],
        trigger="cron",
        hour=8,
        minute=0,
        id="daily_whatsapp_2day_reminder",
        replace_existing=True,
    )
    scheduler.add_job(
        func=sync_expired_memberships,
        args=[app],
        trigger="cron",
        hour=0,
        minute=5,
        id="daily_expiry_status_sync",
        replace_existing=True,
    )
    scheduler.start()
