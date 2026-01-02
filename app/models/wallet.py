"""
Digital wallet models for tracking wallet balances and transactions
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import NUMERIC, Text
from typing import Optional
from datetime import datetime
from decimal import Decimal
import uuid


class Wallet(SQLModel, table=True):
    """Digital wallets (Paytm, PhonePe, GPay, etc.)"""

    __tablename__ = "wallets"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Wallet details
    wallet_name: str = Field(
        max_length=100,
        description="Wallet name (e.g., 'Paytm', 'PhonePe', 'Google Pay')",
    )
    wallet_type: str = Field(
        max_length=50, description="'paytm', 'phonepe', 'gpay', 'amazonpay', 'other'"
    )
    wallet_number: Optional[str] = Field(
        default=None, max_length=50, description="Linked phone number or ID"
    )

    # Balance tracking
    current_balance: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Current wallet balance",
    )
    track_balance: bool = Field(
        default=True,
        description="Whether to track actual balance or just transactions",
    )

    # Status
    is_active: bool = Field(default=True, description="Whether wallet is active")

    # Notes
    notes: Optional[str] = Field(default=None, max_length=500)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class WalletTransaction(SQLModel, table=True):
    """Wallet-specific transactions (loads, transfers, spends)"""

    __tablename__ = "wallet_transactions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    wallet_id: uuid.UUID = Field(
        foreign_key="wallets.id", index=True, description="Associated wallet"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked general transaction",
    )

    # Transaction details
    transaction_type: str = Field(
        max_length=50,
        description="'load', 'spend', 'transfer_out', 'transfer_in', 'refund', 'cashback'",
    )
    amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Transaction amount"
    )
    transaction_date: datetime = Field(
        index=True, description="Date and time of transaction"
    )

    # Balance tracking
    balance_before: Optional[Decimal] = Field(
        default=None, sa_column=Column(NUMERIC(15, 2))
    )
    balance_after: Optional[Decimal] = Field(
        default=None, sa_column=Column(NUMERIC(15, 2))
    )

    # Details
    merchant: Optional[str] = Field(
        default=None, max_length=200, description="Merchant for spends"
    )
    description: Optional[str] = Field(default=None, max_length=500)

    # Source information
    source: str = Field(
        default="manual",
        max_length=50,
        description="'manual', 'sms', 'email', 'auto'",
    )
    reference_number: Optional[str] = Field(
        default=None, max_length=100, description="Wallet transaction ID"
    )

    # Exclude from spending
    exclude_from_spending: bool = Field(
        default=False,
        description="True for loads/transfers (not actual expenses)",
    )

    # Notes
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
