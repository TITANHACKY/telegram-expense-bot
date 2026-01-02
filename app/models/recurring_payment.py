"""
Recurring Payment models
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, JSON, NUMERIC
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
import uuid


class RecurringPayment(SQLModel, table=True):
    """Subscription and recurring payment tracking"""

    __tablename__ = "recurring_payments"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    credit_card_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="credit_cards.id",
        description="Payment method (credit card)",
    )
    category_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transaction_categories.id",
        description="Transaction category",
    )

    # Subscription details
    service_name: str = Field(
        max_length=255, description="Service name (Netflix, Spotify, etc.)"
    )
    amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Recurring amount"
    )
    currency: str = Field(default="INR", max_length=3, description="Currency code")

    # Billing schedule
    billing_day: int = Field(description="Day of month (1-31, or 0 for last day)")
    billing_frequency: str = Field(
        max_length=50,
        default="monthly",
        description="Frequency: 'monthly', 'yearly', 'quarterly'",
    )

    # Dates
    start_date: date = Field(description="Subscription start date")
    next_billing_date: date = Field(
        index=True, description="Next expected billing date"
    )
    end_date: Optional[date] = Field(
        default=None, description="Subscription end date (if cancelled)"
    )

    # Status
    status: str = Field(
        default="active",
        max_length=50,
        description="Status: 'active', 'paused', 'cancelled'",
    )

    # Reminders
    reminder_days_before: int = Field(
        default=1, description="Days before to send reminder"
    )
    reminder_enabled: bool = Field(default=True, description="Enable/disable reminders")

    # Payment method
    payment_method: Optional[str] = Field(
        default=None, max_length=100, description="Payment method (UPI, card, etc.)"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class RecurringPaymentHistory(SQLModel, table=True):
    """History of recurring payment charges"""

    __tablename__ = "recurring_payment_history"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recurring_payment_id: uuid.UUID = Field(
        foreign_key="recurring_payments.id",
        index=True,
        description="Parent recurring payment",
    )
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked transaction (if charged)",
    )

    # Charge details
    expected_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Expected charge amount"
    )
    actual_amount: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Actual charged amount",
    )

    expected_date: date = Field(description="Expected charge date")
    actual_date: Optional[datetime] = Field(
        default=None, description="Actual charge date"
    )

    # Status
    status: str = Field(
        default="pending",
        max_length=50,
        description="Status: 'pending', 'charged', 'failed', 'skipped'",
    )

    # Notes
    notes: Optional[str] = Field(
        default=None, max_length=500, description="Additional notes"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
