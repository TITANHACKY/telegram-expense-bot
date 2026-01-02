"""
Transaction API routes
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlmodel import Session, select
from typing import List, Optional
from datetime import datetime
from decimal import Decimal
import uuid

from app.database import get_session
from app.models.transaction import Transaction, TransactionCategory
from app.services.user_service import get_user_uuid

router = APIRouter()


@router.get("/")
async def get_transactions(
    user_id: int = Query(..., description="Telegram user ID"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    category_id: Optional[uuid.UUID] = None,
    limit: int = Query(100, le=500),
    offset: int = 0,
    session: Session = Depends(get_session),
):
    """
    Get user's transactions with optional filters
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    query = select(Transaction).where(
        Transaction.user_id == user_uuid, Transaction.deleted_at.is_(None)
    )
    if end_date:
        query = query.where(Transaction.transaction_date <= end_date)
    if category_id:
        query = query.where(Transaction.category_id == category_id)

    query = query.order_by(Transaction.transaction_date.desc())
    query = query.offset(offset).limit(limit)

    transactions = session.exec(query).all()

    return {
        "transactions": transactions,
        "count": len(transactions),
        "limit": limit,
        "offset": offset,
    }


@router.post("/")
async def create_transaction(
    user_id: int = Query(..., description="Telegram user ID"),
    amount: Decimal = Query(..., description="Transaction amount"),
    merchant: str = Query(..., description="Merchant name"),
    transaction_type: str = Query(..., description="'debit' or 'credit'"),
    transaction_date: Optional[datetime] = None,
    category_id: Optional[uuid.UUID] = None,
    description: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """
    Create a new transaction manually
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    transaction = Transaction(
        user_id=user_uuid,
        amount=amount,
        merchant=merchant,
        transaction_type=transaction_type,
        transaction_date=transaction_date or datetime.utcnow(),
        category_id=category_id,
        description=description,
        source="manual",
    )

    session.add(transaction)
    session.commit()
    session.refresh(transaction)

    return {"message": "Transaction created successfully", "transaction": transaction}


@router.get("/categories")
async def get_categories(
    user_id: int = Query(..., description="Telegram user ID"),
    session: Session = Depends(get_session),
):
    """
    Get user's transaction categories
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    categories = session.exec(
        select(TransactionCategory).where(TransactionCategory.user_id == user_uuid)
    ).all()


@router.post("/categories")
async def create_category(
    user_id: int = Query(..., description="Telegram user ID"),
    category_name: str = Query(..., description="Category name"),
    category_color: Optional[str] = None,
    icon: Optional[str] = None,
    budget_limit: Optional[Decimal] = None,
    session: Session = Depends(get_session),
):
    """
    Create a new transaction category
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    category = TransactionCategory(
        user_id=user_uuid,
        category_name=category_name,
        category_color=category_color,
        icon=icon,
        budget_limit=budget_limit,
    )

    session.add(category)
    session.commit()
    session.refresh(category)

    return {"message": "Category created successfully", "category": category}
