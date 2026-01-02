"""
EMI management models for credit card EMI tracking
"""

from sqlmodel import SQLModel, Field, Column
from sqlalchemy import NUMERIC
from typing import Optional
from datetime import datetime, date
from decimal import Decimal
import uuid


class EMI(SQLModel, table=True):
    """EMI (Equated Monthly Installment) records for credit cards"""

    __tablename__ = "emis"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    credit_card_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="credit_cards.id",
        description="Associated credit card",
    )

    # EMI details
    emi_name: str = Field(max_length=200, description="Description of EMI")
    merchant: str = Field(max_length=200, description="Merchant/store name")

    # Financial details
    total_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Total purchase amount"
    )
    down_payment: Optional[Decimal] = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Down payment made",
    )
    emi_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)),
        description="Monthly installment amount",
    )
    interest_rate: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(NUMERIC(5, 2)),
        description="Annual interest rate percentage",
    )
    total_tenure: int = Field(description="Total number of installments")

    # Dates
    purchase_date: date = Field(description="Date of purchase")
    first_installment_date: date = Field(description="Date of first EMI installment")

    # Status tracking
    status: str = Field(
        default="active",
        max_length=50,
        description="'active', 'paid_off', 'cancelled'",
    )
    installments_paid: int = Field(
        default=0, description="Number of installments paid so far"
    )
    total_paid: Decimal = Field(
        default=Decimal("0.00"),
        sa_column=Column(NUMERIC(15, 2)),
        description="Total amount paid so far",
    )
    remaining_balance: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)),
        description="Remaining amount to be paid",
    )

    # Auto-deduction
    auto_deduct: bool = Field(
        default=True, description="Whether EMI is auto-deducted monthly"
    )

    # Notes
    notes: Optional[str] = Field(default=None, max_length=500)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = Field(
        default=None, description="Date when EMI was fully paid"
    )


class EMIInstallment(SQLModel, table=True):
    """Individual EMI installment records"""

    __tablename__ = "emi_installments"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    emi_id: uuid.UUID = Field(
        foreign_key="emis.id", index=True, description="Associated EMI"
    )
    transaction_id: Optional[uuid.UUID] = Field(
        default=None,
        foreign_key="transactions.id",
        description="Linked transaction record",
    )

    # Installment details
    installment_number: int = Field(description="Installment sequence number")
    installment_amount: Decimal = Field(
        sa_column=Column(NUMERIC(15, 2)), description="Amount for this installment"
    )
    due_date: date = Field(index=True, description="Due date for this installment")
    paid_date: Optional[date] = Field(default=None, description="Actual payment date")

    # Status
    status: str = Field(
        default="pending",
        max_length=50,
        description="'pending', 'paid', 'overdue', 'waived'",
    )

    # Principal and interest breakdown (optional)
    principal_component: Optional[Decimal] = Field(
        default=None, sa_column=Column(NUMERIC(15, 2))
    )
    interest_component: Optional[Decimal] = Field(
        default=None, sa_column=Column(NUMERIC(15, 2))
    )

    # Notes
    notes: Optional[str] = Field(default=None, max_length=500)

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
