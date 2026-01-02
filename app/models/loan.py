"""
Loan management models for tracking debit card loans
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import Text, NUMERIC
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
import uuid


class LoanAccount(SQLModel, table=True):
    """Loan accounts (like debit card loans, personal loans)"""

    __tablename__ = "loan_accounts"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)

    # Loan details
    loan_name: str = Field(max_length=200, description="Name/description of loan")
    loan_type: str = Field(
        max_length=50,
        description="Type: 'debit_card', 'personal', 'business', 'other'",
    )
    lender: str = Field(max_length=200, description="Bank or lender name")

    # Financial details
    principal_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Original loan amount"
    )
    interest_rate: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(5, 2)),
        description="Annual interest rate percentage",
    )
    tenure_months: Optional[int] = Field(
        default=None, description="Loan tenure in months"
    )
    disbursement_date: date = Field(description="Date when loan was disbursed")

    # Status
    status: str = Field(
        default="active",
        max_length=50,
        description="'active', 'paid_off', 'closed'",
    )
    total_paid: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Total amount paid so far",
    )
    principal_paid: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Principal amount paid so far",
    )
    interest_paid: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Interest amount paid so far",
    )
    remaining_balance: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)),
        description="Remaining principal amount to be paid",
    )

    # Notes
    notes: Optional[str] = Field(
        default=None, sa_column=Column(Text), description="Additional notes"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    closed_at: Optional[datetime] = Field(
        default=None, description="Date when loan was fully paid"
    )


class LoanRepayment(SQLModel, table=True):
    """Individual loan repayment transactions"""

    __tablename__ = "loan_repayments"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    loan_account_id: uuid.UUID = Field(
        foreign_key="loan_accounts.id", index=True, description="Associated loan"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked transaction record",
    )

    # Payment details
    payment_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Amount paid"
    )
    principal_component: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Principal portion of payment",
    )
    interest_component: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(15, 2)),
        description="Interest portion of payment",
    )
    payment_date: date = Field(index=True, description="Date of repayment")

    # Payment method
    payment_mode: str = Field(
        max_length=50,
        description="'auto_deduct', 'manual', 'bank_transfer', 'cash'",
    )

    # Notes
    notes: Optional[str] = Field(default=None, max_length=500)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
