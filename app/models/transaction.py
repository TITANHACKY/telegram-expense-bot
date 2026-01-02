"""
Transaction and Category models
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, NUMERIC
from typing import Optional
from datetime import datetime
from decimal import Decimal
import uuid


class TransactionCategory(SQLModel, table=True):
    """Transaction categories for organizing expenses"""

    __tablename__ = "transaction_categories"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    category_name: str = Field(max_length=100, description="Category name")
    category_color: Optional[str] = Field(
        default="#6B7280", max_length=10, description="Hex color code"
    )
    icon: Optional[str] = Field(
        default="📦", max_length=50, description="Emoji or icon"
    )

    # Budget
    budget_limit: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Monthly budget limit",
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class Transaction(SQLModel, table=True):
    """All financial transactions"""

    __tablename__ = "transactions"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    credit_card_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="credit_cards.id",
        description="Associated credit card",
    )
    category_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transaction_categories.id",
        description="Transaction category",
    )

    # Transaction details
    amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Transaction amount"
    )
    merchant: str = Field(max_length=255, description="Merchant or payee name")
    transaction_type: str = Field(max_length=50, description="'debit' or 'credit'")
    transaction_date: datetime = Field(index=True, description="Date of transaction")

    description: Optional[str] = Field(
        default=None, max_length=500, description="Additional notes"
    )

    # New fields for feature integration
    exclude_from_spending: bool = Field(
        default=False,
        description="Exclude from spending analytics (transfers, loan repayments)",
    )
    transaction_subtype: Optional[str] = Field(
        default=None,
        max_length=50,
        description="'spending', 'transfer', 'loan_repayment', 'emi_payment', 'wallet_load'",
    )

    # Linkage to new features
    linked_loan_id: Optional[uuid.UUID] = Field(
        default=None, description="Link to loan_accounts.id if loan repayment"
    )
    linked_emi_id: Optional[uuid.UUID] = Field(
        default=None, description="Link to emis.id if EMI payment"
    )
    linked_transfer_id: Optional[uuid.UUID] = Field(
        default=None, description="Link to account_transfers.id if transfer"
    )
    linked_wallet_id: Optional[uuid.UUID] = Field(
        default=None, description="Link to wallets.id if wallet transaction"
    )

    # Source tracking
    source: str = Field(
        default="manual",
        max_length=50,
        description="Source: 'email', 'manual', 'split'",
    )
    source_id: Optional[str] = Field(
        default=None, max_length=255, description="ID from source (email_id, split_id)"
    )
    external_id: Optional[str] = Field(
        default=None,
        max_length=255,
        unique=True,
        index=True,
        description="Unique hash for deduplication",
    )

    # Status
    status: str = Field(
        default="confirmed",
        max_length=50,
        description="'confirmed', 'pending', 'disputed'",
    )

    # Metadata
    raw_data: Optional[str] = Field(
        default=None, sa_column=Column(Text), description="Raw email or source data"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow, index=True)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    deleted_at: Optional[datetime] = Field(
        default=None, description="Soft delete timestamp"
    )
