"""
Test transaction service
"""

import pytest
from decimal import Decimal
from datetime import datetime

from app.services.transaction_service import TransactionService
from app.models.transaction import Transaction


def test_create_transaction(session, sample_user):
    """Test creating a transaction"""
    transaction = TransactionService.create_transaction(
        session=session,
        user_id=sample_user.id,
        amount=Decimal("500.00"),
        merchant="Test Merchant",
        transaction_type="debit",
        description="Test transaction",
    )

    assert transaction.id is not None
    assert transaction.amount == Decimal("500.00")
    assert transaction.merchant == "Test Merchant"
    assert transaction.transaction_type == "debit"
    assert transaction.source == "manual"
    assert transaction.status == "confirmed"


def test_get_user_transactions(session, sample_user):
    """Test fetching user transactions"""
    # Create test transactions
    TransactionService.create_transaction(
        session=session,
        user_id=sample_user.id,
        amount=Decimal("100.00"),
        merchant="Merchant 1",
        transaction_type="debit",
    )

    TransactionService.create_transaction(
        session=session,
        user_id=sample_user.id,
        amount=Decimal("200.00"),
        merchant="Merchant 2",
        transaction_type="debit",
    )

    transactions = TransactionService.get_user_transactions(
        session=session, user_id=sample_user.id
    )

    assert len(transactions) == 2


def test_soft_delete_transaction(session, sample_user):
    """Test soft deleting a transaction"""
    transaction = TransactionService.create_transaction(
        session=session,
        user_id=sample_user.id,
        amount=Decimal("500.00"),
        merchant="Test Merchant",
        transaction_type="debit",
    )

    result = TransactionService.soft_delete_transaction(
        session=session, transaction_id=transaction.id
    )

    assert result is True

    # Verify transaction is soft deleted
    session.refresh(transaction)
    assert transaction.deleted_at is not None
