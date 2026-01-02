"""
Friend and Peer Transaction models
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, NUMERIC
from typing import Optional
from datetime import datetime
from decimal import Decimal
import uuid


class Friend(SQLModel, table=True):
    """Friends for peer transactions and splits"""

    __tablename__ = "friends"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Friend details
    friend_name: str = Field(max_length=255, description="Friend's name")
    friend_phone: Optional[str] = Field(
        default=None, max_length=20, description="Phone number"
    )
    friend_email: Optional[str] = Field(
        default=None, max_length=255, description="Email address"
    )
    friend_upi: Optional[str] = Field(
        default=None, max_length=100, description="UPI ID"
    )

    # Telegram integration (optional)
    telegram_id: Optional[int] = Field(
        default=None, description="Friend's Telegram ID if they use the bot"
    )

    # Notes
    notes: Optional[str] = Field(
        default=None, sa_column=Column(Text), description="Additional notes"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class PeerTransaction(SQLModel, table=True):
    """Peer-to-peer borrowing and lending"""

    __tablename__ = "peer_transactions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    friend_id: uuid.UUID = Field(foreign_key="friends.id", index=True)

    # Transaction details
    transaction_type: str = Field(
        max_length=50,
        description="Type: 'lend' (you lent money) or 'borrow' (you borrowed money)",
    )
    amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Transaction amount"
    )

    description: str = Field(max_length=500, description="Reason for transaction")

    # Dates
    transaction_date: datetime = Field(
        default_factory=datetime.utcnow, description="Transaction date"
    )
    due_date: Optional[datetime] = Field(
        default=None, description="Expected settlement date"
    )
    settled_date: Optional[datetime] = Field(
        default=None, description="Actual settlement date"
    )

    # Settlement
    status: str = Field(
        default="pending",
        max_length=50,
        description="Status: 'pending', 'partial', 'settled'",
    )
    settled_amount: Decimal = Field(
        default=0, sa_column=Column(NUMERIC(15, 2)), description="Amount settled so far"
    )

    # Linked transactions (for settlements)
    parent_transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="peer_transactions.id",
        description="Parent transaction if this is a settlement",
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
