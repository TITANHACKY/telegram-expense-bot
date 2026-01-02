"""
Background task scheduler using APScheduler
Handles recurring payment reminders and other periodic tasks
"""

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime, date, timedelta
from sqlmodel import Session, select
from app.database import engine
from app.models.user import User
from app.models.recurring_payment import RecurringPayment
from app.config import settings
from typing import Optional
import logging

logger = logging.getLogger(__name__)

# Global scheduler instance
scheduler: Optional[AsyncIOScheduler] = None
telegram_app = None  # Will be set from main.py


def set_telegram_app(app):
    """Set the telegram application instance for sending messages"""
    global telegram_app
    telegram_app = app


async def send_telegram_message(
    user_telegram_id: int, message: str, parse_mode: str = "HTML"
):
    """Send a telegram message to a user"""
    global telegram_app
    if telegram_app and telegram_app.bot:
        try:
            await telegram_app.bot.send_message(
                chat_id=user_telegram_id, text=message, parse_mode=parse_mode
            )
            return True
        except Exception as e:
            logger.error(f"Failed to send message to {user_telegram_id}: {e}")
            return False
    else:
        logger.warning("Telegram app not initialized, cannot send message")
        return False


async def check_recurring_payment_reminders():
    """
    Check for upcoming recurring payments and send reminders
    Runs daily at 9 AM
    """
    logger.info("Checking recurring payment reminders...")

    with Session(engine) as session:
        # Get all active recurring payments
        recurring_payments = session.exec(
            select(RecurringPayment).where(
                RecurringPayment.status == "active",
                RecurringPayment.reminder_enabled == True,
            )
        ).all()

        today = date.today()
        reminders_sent = 0

        for payment in recurring_payments:
            # Check if reminder should be sent
            days_until_billing = (payment.next_billing_date - today).days

            if days_until_billing == payment.reminder_days_before:
                # Get user
                user = session.get(User, payment.user_id)
                if not user:
                    continue

                # Get card info if available
                card_text = ""
                if payment.credit_card_id:
                    from app.models.credit_card import CreditCard

                    card = session.get(CreditCard, payment.credit_card_id)
                    if card:
                        card_text = (
                            f"\n💳 Card: {card.card_name} (••{card.last_4_digits})"
                        )

                # Send reminder
                message = (
                    f"🔔 <b>Subscription Reminder</b>\n\n"
                    f"📝 {payment.service_name}\n"
                    f"💰 Amount: ₹{payment.amount}\n"
                    f"📅 Due: {payment.next_billing_date.strftime('%d %b %Y')}{card_text}\n\n"
                    f"Your subscription will be charged tomorrow!"
                )

                success = await send_telegram_message(user.telegram_id, message)
                if success:
                    reminders_sent += 1
                    logger.info(
                        f"Sent reminder for {payment.service_name} to user {user.telegram_id}"
                    )

        logger.info(f"Sent {reminders_sent} recurring payment reminders")


async def update_next_billing_dates():
    """
    Update next billing dates for recurring payments that have passed
    Runs daily at midnight
    """
    logger.info("Updating next billing dates...")

    with Session(engine) as session:
        from dateutil.relativedelta import relativedelta

        today = date.today()

        # Get recurring payments with past billing dates
        recurring_payments = session.exec(
            select(RecurringPayment).where(
                RecurringPayment.status == "active",
                RecurringPayment.next_billing_date < today,
            )
        ).all()

        updated = 0

        for payment in recurring_payments:
            # Calculate next billing date based on frequency
            if payment.billing_frequency == "monthly":
                delta = relativedelta(months=1)
            elif payment.billing_frequency == "yearly":
                delta = relativedelta(years=1)
            elif payment.billing_frequency == "quarterly":
                delta = relativedelta(months=3)
            else:
                continue

            # Keep adding delta until date is in the future
            next_date = payment.next_billing_date
            while next_date < today:
                next_date += delta

            payment.next_billing_date = next_date
            payment.updated_at = datetime.utcnow()
            session.add(payment)
            updated += 1

        session.commit()
        logger.info(f"Updated {updated} next billing dates")


async def check_budget_alerts():
    """
    Check for budget overruns and send alerts
    Runs daily at 6 PM
    """
    logger.info("Checking budget alerts...")

    with Session(engine) as session:
        from app.models.transaction import Transaction, TransactionCategory
        from datetime import datetime
        from sqlalchemy import func
        from decimal import Decimal

        # Get current month start
        start_of_month = datetime.now().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # Get all categories with budgets
        categories = session.exec(
            select(TransactionCategory).where(
                TransactionCategory.budget_limit.isnot(None)
            )
        ).all()

        alerts_sent = 0

        for category in categories:
            # Get spending for this category this month
            spent = session.exec(
                select(func.sum(Transaction.amount)).where(
                    Transaction.user_id == category.user_id,
                    Transaction.category_id == category.id,
                    Transaction.transaction_type == "debit",
                    Transaction.transaction_date >= start_of_month,
                    Transaction.deleted_at.is_(None),
                )
            ).first() or Decimal(0)

            budget = category.budget_limit
            percentage = (spent / budget * 100) if budget > 0 else 0

            # Send alerts at 80%, 90%, and 100%
            if percentage >= 80 and percentage < 90:
                threshold = 80
            elif percentage >= 90 and percentage < 100:
                threshold = 90
            elif percentage >= 100:
                threshold = 100
            else:
                continue

            # Get user
            user = session.get(User, category.user_id)
            if not user:
                continue

            # Determine status
            if percentage >= 100:
                status = "🔴 Over Budget"
                emoji = "⚠️"
            elif percentage >= 90:
                status = "🟠 Warning"
                emoji = "⚠️"
            else:
                status = "🟡 Alert"
                emoji = "ℹ️"

            remaining = budget - spent

            message = (
                f"{emoji} <b>Budget Alert</b>\n\n"
                f"📁 Category: {category.category_name}\n"
                f"💰 Spent: ₹{spent:,.2f} / ₹{budget:,.2f}\n"
                f"📊 Usage: {percentage:.0f}%\n"
                f"📉 Remaining: ₹{remaining:,.2f}\n\n"
                f"{status}\n\n"
                f"Use /budgetstatus to view all budgets."
            )

            success = await send_telegram_message(user.telegram_id, message)
            if success:
                alerts_sent += 1
                logger.info(
                    f"Sent budget alert for {category.category_name} to user {user.telegram_id}"
                )

        logger.info(f"Sent {alerts_sent} budget alerts")


async def cleanup_old_data():
    """
    Cleanup old soft-deleted data
    Runs weekly on Sunday at 2 AM
    """
    logger.info("Running data cleanup...")

    with Session(engine) as session:
        from app.models.transaction import Transaction

        # Delete soft-deleted transactions older than 90 days
        cutoff_date = datetime.utcnow() - timedelta(days=90)

        old_transactions = session.exec(
            select(Transaction).where(
                Transaction.deleted_at.isnot(None), Transaction.deleted_at < cutoff_date
            )
        ).all()

        count = 0
        for txn in old_transactions:
            session.delete(txn)
            count += 1

        session.commit()
        logger.info(f"Cleaned up {count} old soft-deleted transactions")


def start_scheduler():
    """Initialize and start the background scheduler"""
    global scheduler

    if scheduler is not None:
        logger.warning("Scheduler already started")
        return scheduler

    scheduler = AsyncIOScheduler()

    # Add jobs

    # Daily at 9 AM - Check recurring payment reminders
    scheduler.add_job(
        check_recurring_payment_reminders,
        CronTrigger(hour=9, minute=0),
        id="recurring_reminders",
        name="Check recurring payment reminders",
        replace_existing=True,
    )

    # Daily at midnight - Update next billing dates
    scheduler.add_job(
        update_next_billing_dates,
        CronTrigger(hour=0, minute=0),
        id="update_billing_dates",
        name="Update next billing dates",
        replace_existing=True,
    )

    # Daily at 6 PM - Check budget alerts
    scheduler.add_job(
        check_budget_alerts,
        CronTrigger(hour=18, minute=0),
        id="budget_alerts",
        name="Check budget alerts",
        replace_existing=True,
    )

    # Weekly on Sunday at 2 AM - Cleanup old data
    scheduler.add_job(
        cleanup_old_data,
        CronTrigger(day_of_week="sun", hour=2, minute=0),
        id="cleanup_old_data",
        name="Cleanup old data",
        replace_existing=True,
    )

    # Email sync job - Only if enabled in settings
    if settings.ENABLE_EMAIL_SYNC:
        from app.background.email_sync import email_sync_job

        # Every 10 minutes - Check for new emails
        scheduler.add_job(
            email_sync_job,
            CronTrigger(minute="*/10"),
            id="email_sync",
            name="Email sync job",
            replace_existing=True,
        )
        logger.info("Email sync job enabled - running every 10 minutes")

    scheduler.start()
    logger.info("Background scheduler started successfully")

    return scheduler


def stop_scheduler():
    """Stop the background scheduler"""
    global scheduler

    if scheduler is not None:
        scheduler.shutdown()
        scheduler = None
        logger.info("Background scheduler stopped")
