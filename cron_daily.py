"""
Standalone daily cron script for PythonAnywhere Scheduled Tasks.
Runs membership expiry sync and dispatches 2-day prior WhatsApp reminders.
"""

from app import app
from services.scheduler_service import (
    run_two_day_expiry_reminders,
    sync_expired_memberships,
)

if __name__ == "__main__":
    expired_count = sync_expired_memberships(app)
    dispatched = run_two_day_expiry_reminders(app)
    print(f"Expired synced: {expired_count} | 2-day reminders dispatched: {len(dispatched)}")
