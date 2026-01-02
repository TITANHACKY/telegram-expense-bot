"""
Flexible recurring payment models with variable frequency support
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import NUMERIC, JSON
from typing import Optional, Dict, Any
from datetime import datetime, date
from decimal import Decimal
import uuid


class RecurringOccurrence(SQLModel, table=True):
    """Individual occurrences of flexible recurring payments"""

    __tablename__ = "recurring_occurrences"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    recurring_payment_id: uuid.UUID = Field(
        foreign_key="recurring_payments.id",
        index=True,
        description="Parent recurring payment",
    )
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked transaction if logged",
    )

    # Occurrence details
    occurrence_date: date = Field(index=True, description="Date of this occurrence")
    expected_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)),
        description="Expected payment amount",
    )
    actual_amount: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Actual amount paid (if different)",
    )

    # Status
    status: str = Field(
        default="pending",
        max_length=50,
        description="'pending', 'paid', 'skipped', 'missed'",
    )
    logged_at: Optional[datetime] = Field(
        default=None, description="When payment was logged"
    )

    # Flexibility tracking
    skipped: bool = Field(
        default=False, description="Whether user manually skipped this"
    )
    skip_reason: Optional[str] = Field(
        default=None, max_length=500, description="Why payment was skipped"
    )

    # Time-specific details
    time_of_day: Optional[str] = Field(
        default=None,
        max_length=50,
        description="'breakfast', 'lunch', 'dinner', 'morning', 'evening'",
    )

    # Notes
    notes: Optional[str] = Field(default=None, max_length=500)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
