"""
Email sync background task
Periodically checks email for new bank transactions
"""

import asyncio
import imaplib
import email
from email.header import decode_header
from typing import List, Dict, Optional
from datetime import datetime

from app.config import settings
from app.database import engine
from app.models.credit_card import EmailAccount
from app.services.email_processor import EmailProcessor
from app.services.encryption import decrypt_string
from app.services.transaction_service import TransactionService
from sqlmodel import Session, select

# Global telegram app instance for sending notifications
telegram_app = None


def set_telegram_app(app):
    """Set the telegram app instance for sending notifications"""
    global telegram_app
    telegram_app = app


async def send_telegram_notification(user_id: int, message: str):
    """Send a Telegram notification to a user"""
    if not telegram_app:
        print("Telegram app not set, cannot send notification")
        return False

    try:
        await telegram_app.bot.send_message(
            chat_id=user_id, text=message, parse_mode="Markdown"
        )
        return True
    except Exception as e:
        print(f"Error sending Telegram notification: {str(e)}")
        return False


class EmailSyncTask:
    """Background task for syncing emails"""

    @staticmethod
    def connect_to_email(email_address: str, password: str) -> imaplib.IMAP4_SSL:
        """
        Connect to email via IMAP
        """
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(email_address, password)
        return mail

    @staticmethod
    def fetch_unread_emails(mail: imaplib.IMAP4_SSL) -> List[Dict]:
        """
        Fetch unread emails from inbox
        """
        mail.select("inbox")

        # Search for unread emails
        status, messages = mail.search(None, "UNSEEN")

        if status != "OK":
            return []

        email_ids = messages[0].split()
        emails = []

        for email_id in email_ids[-10:]:  # Process last 10 unread emails
            status, msg_data = mail.fetch(email_id, "(RFC822)")

            if status != "OK":
                continue

            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])

                    # Decode subject
                    subject = decode_header(msg["Subject"])[0][0]
                    if isinstance(subject, bytes):
                        subject = subject.decode()

                    # Get sender
                    sender = msg.get("From")

                    # Get body
                    body = ""
                    if msg.is_multipart():
                        for part in msg.walk():
                            if part.get_content_type() == "text/plain":
                                body = part.get_payload(decode=True).decode()
                                break
                    else:
                        body = msg.get_payload(decode=True).decode()

                    emails.append(
                        {
                            "email_id": email_id.decode(),
                            "subject": subject,
                            "sender": sender,
                            "body": body,
                            "date": msg.get("Date"),
                        }
                    )

        return emails

    @staticmethod
    async def sync_email_account(email_account: EmailAccount):
        """
        Sync a single email account
        """
        try:
            # Decrypt password
            if not email_account.encrypted_password:
                print(f"No password configured for {email_account.email}")
                return

            password = decrypt_string(email_account.encrypted_password)

            # Connect to email
            mail = EmailSyncTask.connect_to_email(email_account.email, password)

            # Fetch unread emails
            emails = EmailSyncTask.fetch_unread_emails(mail)

            print(f"Found {len(emails)} unread emails for {email_account.email}")

            # Process each email
            for email_data in emails:
                # Check if it's a bank transaction email
                if not EmailSyncTask.is_transaction_email(
                    email_data["subject"], email_data["body"]
                ):
                    continue

                # Parse transaction
                transaction_data = EmailProcessor.parse_transaction(
                    email_data["body"], email_data["sender"]
                )

                if transaction_data["success"] and transaction_data["confidence"] > 50:
                    # Create transaction in database
                    with Session(engine) as txn_session:
                        transaction_service = TransactionService(txn_session)

                        transaction = transaction_service.create_transaction(
                            user_id=email_account.user_id,
                            amount=transaction_data["amount"],
                            merchant=transaction_data.get("merchant", "Unknown"),
                            transaction_type=transaction_data["transaction_type"],
                            transaction_date=datetime.utcnow(),
                            description=f"Auto-imported from email",
                            source="email",
                            external_id=email_data[
                                "email_id"
                            ],  # Use email ID to prevent duplicates
                        )

                        print(f"Transaction created: {transaction.id}")

                        # Send Telegram notification
                        transaction_type_emoji = (
                            "💸"
                            if transaction_data["transaction_type"] == "debit"
                            else "💰"
                        )
                        transaction_type_text = (
                            "debited from"
                            if transaction_data["transaction_type"] == "debit"
                            else "credited to"
                        )

                        notification_message = (
                            f"{transaction_type_emoji} *Transaction Alert*\n\n"
                            f"Amount: ₹{transaction_data['amount']:,.2f} {transaction_type_text} your account\n"
                            f"Merchant: {transaction_data.get('merchant', 'Unknown')}\n"
                            f"Time: {datetime.utcnow().strftime('%d %b %Y, %I:%M %p')}\n"
                            f"Source: Email (auto-imported)\n\n"
                            f"_Transaction ID: {transaction.id}_"
                        )

                        # Send notification asynchronously
                        await send_telegram_notification(
                            email_account.user_id, notification_message
                        )

            # Update last sync time
            with Session(engine) as session:
                email_account.last_sync = datetime.utcnow()
                session.add(email_account)
                session.commit()

            mail.logout()

        except Exception as e:
            print(f"Error syncing email {email_account.email}: {str(e)}")

    @staticmethod
    def is_transaction_email(subject: str, body: str) -> bool:
        """
        Check if email is a transaction notification
        """
        keywords = [
            "transaction",
            "debited",
            "credited",
            "spent",
            "purchase",
            "payment",
            "card",
            "account",
        ]

        subject_lower = subject.lower()
        body_lower = body.lower()

        return any(kw in subject_lower or kw in body_lower for kw in keywords)

    @staticmethod
    async def run_sync_job():
        """
        Main sync job - runs periodically
        """
        if not settings.ENABLE_EMAIL_SYNC:
            print("Email sync is disabled")
            return

        print("Starting email sync job...")

        with Session(engine) as session:
            # Get all active email accounts
            email_accounts = session.exec(
                select(EmailAccount).where(
                    EmailAccount.is_active == True, EmailAccount.sync_enabled == True
                )
            ).all()

            print(f"Found {len(email_accounts)} email accounts to sync")

            # Sync each account
            for account in email_accounts:
                await EmailSyncTask.sync_email_account(account)

        print("Email sync job completed")


# Standalone function to be called by scheduler
async def email_sync_job():
    """Email sync job entry point"""
    await EmailSyncTask.run_sync_job()
