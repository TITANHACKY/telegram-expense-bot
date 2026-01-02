"""
Account transfer models for tracking money movements between accounts
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import NUMERIC, Text
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
import uuid


class AccountTransfer(SQLModel, table=True):
    """Transfers between user's own accounts (not expenses)"""

    __tablename__ = "account_transfers"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Transfer details
    from_account: str = Field(
        max_length=200,
        description="Source account (e.g., 'HDFC Savings', 'Cash', 'Paytm Wallet')",
    )
    to_account: str = Field(
        max_length=200,
        description="Destination account (e.g., 'ICICI Credit Card', 'Fixed Deposit')",
    )
    amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Transfer amount"
    )
    transfer_date: date = Field(index=True, description="Date of transfer")

    # Transaction linkage
    from_transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Debit transaction from source account",
    )
    to_transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Credit transaction to destination account",
    )

    # Transfer details
    transfer_mode: str = Field(
        max_length=50,
        description="'bank_transfer', 'upi', 'cash', 'wallet', 'card_payment', 'other'",
    )
    reference_number: Optional[str] = Field(
        default=None, max_length=100, description="Transaction/reference ID"
    )

    # Purpose and notes
    purpose: Optional[str] = Field(
        default=None,
        max_length=500,
        description="Reason for transfer (e.g., 'Credit card payment', 'Savings')",
    )
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))

    # Status
    status: str = Field(
        default="completed",
        max_length=50,
        description="'completed', 'pending', 'failed'",
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
