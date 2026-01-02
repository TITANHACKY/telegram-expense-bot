"""
Credit Card and Email Account models
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, JSON, NUMERIC
from typing import Optional
from datetime import datetime
from decimal import Decimal
import uuid


class EmailAccount(SQLModel, table=True):
    """Email accounts for monitoring bank transactions"""

    __tablename__ = "email_accounts"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    email: str = Field(max_length=255, description="Email address")
    bank_name: Optional[str] = Field(
        default=None, max_length=100, description="Bank name (HDFC, ICICI, etc.)"
    )

    # Encrypted credentials
    encrypted_password: Optional[str] = Field(
        default=None, sa_column=Column(Text), description="Encrypted email password"
    )

    # Sync status
    last_sync: Optional[datetime] = Field(
        default=None, description="Last successful sync"
    )
    is_active: bool = Field(default=True, description="Account active status")
    sync_enabled: bool = Field(default=False, description="Auto-sync enabled")

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class CreditCard(SQLModel, table=True):
    """Credit/Debit card information"""

    __tablename__ = "credit_cards"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Card details
    card_name: str = Field(
        max_length=255, description="Custom card name (e.g., 'HDFC Personal')"
    )
    card_issuer: str = Field(
        max_length=100, description="Bank/Issuer (HDFC, ICICI, Axis, etc.)"
    )
    last_4_digits: str = Field(max_length=4, description="Last 4 digits of card")
    card_type: str = Field(max_length=50, description="'debit' or 'credit'")

    # Limits
    daily_limit: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Daily spending limit",
    )
    monthly_limit: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Monthly credit limit",
    )

    # Rewards
    reward_type: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Reward type (cashback, points, miles)",
    )
    reward_rate: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(5, 2)),
        description="Reward percentage or points per rupee",
    )

    # Email associations (JSON array of email_account_ids)
    email_account_ids: Optional[dict] = Field(
        default=None, sa_column=Column(JSON), description="Associated email account IDs"
    )

    # Status
    is_active: bool = Field(default=True, description="Card active status")

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
