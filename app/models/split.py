"""
Expense Split models
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, JSON, NUMERIC
from typing import Optional
from datetime import datetime
from decimal import Decimal
import uuid


class ExpenseSplit(SQLModel, table=True):
    """Split expenses among multiple people"""

    __tablename__ = "expense_splits"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(
        foreign_key="users.id", index=True, description="User who created the split"
    )

    # Linked transaction (optional)
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked transaction if split is based on actual expense",
    )

    # Split details
    total_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Total amount to split"
    )
    description: str = Field(max_length=500, description="What the expense was for")

    # Who paid
    paid_by_user: bool = Field(
        default=True, description="Whether the user paid the full amount"
    )

    # Split method
    split_method: str = Field(
        default="equal",
        max_length=50,
        description="Method: 'equal', 'unequal', 'percentage'",
    )

    # Status
    status: str = Field(
        default="active",
        max_length=50,
        description="Status: 'active', 'settled', 'cancelled'",
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class SplitParticipant(SQLModel, table=True):
    """Participants in an expense split"""

    __tablename__ = "split_participants"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    expense_split_id: uuid.UUID = Field(
        foreign_key="expense_splits.id", index=True, description="Parent expense split"
    )

    # Participant identification
    participant_type: str = Field(
        max_length=50,
        description="Type: 'friend' (from friends table) or 'self' (the user)",
    )
    participant_id: Optional[uuid.UUID] = Field(
        default=None,
        description="Friend ID if participant_type='friend', User ID if 'self'",
    )
    participant_name: str = Field(
        max_length=255, description="Participant name for display"
    )

    # Share calculation
    share_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)),
        description="Amount this participant owes/is owed",
    )
    share_percentage: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(5, 2)),
        description="Percentage of total (for percentage split)",
    )

    # Settlement tracking
    paid_amount: Decimal = Field(
        default=0, sa_column=Column(NUMERIC(15, 2)), description="Amount paid so far"
    )

    # Status
    status: str = Field(
        default="pending",
        max_length=50,
        description="Status: 'pending', 'partial', 'settled'",
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
