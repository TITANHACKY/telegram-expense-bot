"""
Reminder tasks - Send reminders for recurring payments and debts
"""

from datetime import datetime, timedelta
from sqlmodel import Session, select
from typing import List

from app.config import settings
from app.database import engine
from app.models.recurring_payment import RecurringPayment
from app.models.friend import PeerTransaction, Friend
from app.models.user import User


class ReminderTask:
    """Background task for sending reminders"""

    @staticmethod
    async def send_telegram_reminder(telegram_id: int, message: str):
        """
        Send reminder via Telegram

        Note: Telegram message sending from background tasks requires
        the bot instance which isn't directly available here.
        Consider implementing via:
        1. Redis pub/sub for real-time notifications
        2. Database flag that triggers on next user interaction
        3. External notification service

        For now, reminders are logged and users can check via bot commands.
        """
        print(f"Would send to {telegram_id}: {message}")

    @staticmethod
    async def check_recurring_payments():
        """
        Check for upcoming recurring payments and send reminders
        """
        if not settings.ENABLE_RECURRING_REMINDERS:
            return

        print("Checking recurring payments...")

        with Session(engine) as session:
            # Get active recurring payments
            today = datetime.utcnow().date()

            recurring_payments = session.exec(
                select(RecurringPayment).where(
                    RecurringPayment.status == "active",
                    RecurringPayment.reminder_enabled == True,
                )
            ).all()

            for payment in recurring_payments:
                # Check if reminder should be sent
                days_until = (payment.next_billing_date - today).days

                if days_until <= payment.reminder_days_before and days_until >= 0:
                    # Send reminder
                    message = (
                        f"🔔 Reminder: {payment.service_name}\n"
                        f"Amount: ₹{payment.amount}\n"
                        f"Due: {payment.next_billing_date.strftime('%d %b %Y')}\n"
                        f"({days_until} day{'s' if days_until != 1 else ''} remaining)"
                    )

                    # Get user's telegram_id from user_id
                    user = session.get(User, payment.user_id)
                    if user:
                        await ReminderTask.send_telegram_reminder(
                            user.telegram_id, message
                        )
                    else:
                        print(f"Reminder (user not found): {message}")

    @staticmethod
    async def check_overdue_debts():
        """
        Check for overdue peer debts and send reminders
        """
        print("Checking overdue debts...")

        with Session(engine) as session:
            today = datetime.utcnow()

            # Get pending peer transactions with due dates
            overdue_transactions = session.exec(
                select(PeerTransaction).where(
                    PeerTransaction.status == "pending",
                    PeerTransaction.due_date.isnot(None),
                    PeerTransaction.due_date < today,
                )
            ).all()

            for transaction in overdue_transactions:
                # Get friend name
                friend = session.get(Friend, transaction.friend_id)
                friend_name = friend.friend_name if friend else "Unknown"

                # Get user for telegram_id
                user = session.get(User, transaction.user_id)

                # Send reminder
                if transaction.transaction_type == "lend":
                    message = (
                        f"⏰ Overdue: You lent ₹{transaction.amount}\n"
                        f"To: {friend_name}\n"
                        f"Reason: {transaction.description}\n"
                        f"Due: {transaction.due_date.strftime('%d %b %Y')}"
                    )
                else:
                    message = (
                        f"⏰ Overdue: You borrowed ₹{transaction.amount}\n"
                        f"From: {friend_name}\n"
                        f"Reason: {transaction.description}\n"
                        f"Due: {transaction.due_date.strftime('%d %b %Y')}"
                    )

                if user:
                    await ReminderTask.send_telegram_reminder(user.telegram_id, message)
                else:
                    print(f"Overdue reminder (user not found): {message}")

    @staticmethod
    async def run_reminder_job():
        """
        Main reminder job - runs periodically
        """
        print("Starting reminder job...")

        await ReminderTask.check_recurring_payments()
        await ReminderTask.check_overdue_debts()

        print("Reminder job completed")


# Standalone function to be called by scheduler
async def reminder_job():
    """Reminder job entry point"""
    await ReminderTask.run_reminder_job()
