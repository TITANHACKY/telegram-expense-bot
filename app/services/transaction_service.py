"""
Transaction service - Business logic for transactions
"""

from sqlmodel import Session, select
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
import uuid
import hashlib

from app.models.transaction import Transaction, TransactionCategory
from app.models.user import User


class TransactionService:
    """Service for transaction operations"""

    @staticmethod
    def create_transaction(
        session: Session,
        user_id: uuid.UUID,
        amount: Decimal,
        merchant: str,
        transaction_type: str,
        transaction_date: Optional[datetime] = None,
        category_id: Optional[uuid.UUID] = None,
        credit_card_id: Optional[uuid.UUID] = None,
        description: Optional[str] = None,
        source: str = "manual",
        source_id: Optional[str] = None,
        raw_data: Optional[str] = None,
    ) -> Transaction:
        """
        Create a new transaction
        """
        # Generate external_id for deduplication
        external_id = None
        if source == "email" and source_id:
            # Create hash of email_id + amount + date for deduplication
            hash_string = f"{source_id}_{amount}_{transaction_date}"
            external_id = hashlib.sha256(hash_string.encode()).hexdigest()

            # Check if transaction already exists
            existing = session.exec(
                select(Transaction).where(Transaction.external_id == external_id)
            ).first()
            if existing:
                return existing

        transaction = Transaction(
            user_id=user_id,
            amount=amount,
            merchant=merchant,
            transaction_type=transaction_type,
            transaction_date=transaction_date or datetime.utcnow(),
            category_id=category_id,
            credit_card_id=credit_card_id,
            description=description,
            source=source,
            source_id=source_id,
            external_id=external_id,
            raw_data=raw_data,
            status="confirmed",
        )

        session.add(transaction)
        session.commit()
        session.refresh(transaction)

        return transaction

    @staticmethod
    def get_user_transactions(
        session: Session,
        user_id: uuid.UUID,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        category_id: Optional[uuid.UUID] = None,
        credit_card_id: Optional[uuid.UUID] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[Transaction]:
        """
        Get user's transactions with filters
        """
        query = select(Transaction).where(
            Transaction.user_id == user_id, Transaction.deleted_at.is_(None)
        )

        if start_date:
            query = query.where(Transaction.transaction_date >= start_date)
        if end_date:
            query = query.where(Transaction.transaction_date <= end_date)
        if category_id:
            query = query.where(Transaction.category_id == category_id)
        if credit_card_id:
            query = query.where(Transaction.credit_card_id == credit_card_id)

        query = query.order_by(Transaction.transaction_date.desc())
        query = query.offset(offset).limit(limit)

        return session.exec(query).all()

    @staticmethod
    def soft_delete_transaction(session: Session, transaction_id: uuid.UUID) -> bool:
        """
        Soft delete a transaction
        """
        transaction = session.get(Transaction, transaction_id)
        if not transaction:
            return False

        transaction.deleted_at = datetime.utcnow()
        session.add(transaction)
        session.commit()

        return True

    @staticmethod
    def get_or_create_category(
        session: Session,
        user_id: uuid.UUID,
        category_name: str,
        icon: Optional[str] = None,
    ) -> TransactionCategory:
        """
        Get existing category or create new one
        """
        category = session.exec(
            select(TransactionCategory).where(
                TransactionCategory.user_id == user_id,
                TransactionCategory.category_name == category_name,
            )
        ).first()

        if not category:
            category = TransactionCategory(
                user_id=user_id, category_name=category_name, icon=icon or "📦"
            )
            session.add(category)
            session.commit()
            session.refresh(category)

        return category
