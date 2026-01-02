"""
Credit Cards API routes
"""

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select
from typing import Optional
from decimal import Decimal
import uuid

from app.database import get_session
from app.models.credit_card import CreditCard, EmailAccount
from app.services.user_service import get_user_uuid
from app.services.encryption import encrypt_string
from fastapi import HTTPException

router = APIRouter()


@router.get("/")
async def get_credit_cards(
    user_id: int = Query(..., description="Telegram user ID"),
    session: Session = Depends(get_session),
):
    """
    Get user's credit cards
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    cards = session.exec(
        select(CreditCard).where(
            CreditCard.user_id == user_uuid, CreditCard.is_active == True
        )
    ).all()

    return {"cards": cards}


@router.post("/")
async def create_credit_card(
    user_id: int = Query(..., description="Telegram user ID"),
    card_name: str = Query(..., description="Card name"),
    card_issuer: str = Query(..., description="Bank/Issuer"),
    last_4_digits: str = Query(..., description="Last 4 digits"),
    card_type: str = Query(..., description="'debit' or 'credit'"),
    monthly_limit: Optional[Decimal] = None,
    reward_type: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """
    Add a new credit card
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    card = CreditCard(
        user_id=user_uuid,
        card_name=card_name,
        card_issuer=card_issuer,
        last_4_digits=last_4_digits,
        card_type=card_type,
        monthly_limit=monthly_limit,
        reward_type=reward_type,
    )

    session.add(card)
    session.commit()
    session.refresh(card)

    return {"message": "Credit card added successfully", "card": card}


@router.get("/email-accounts")
async def get_email_accounts(
    user_id: int = Query(..., description="Telegram user ID"),
    session: Session = Depends(get_session),
):
    """
    Get user's connected email accounts
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    accounts = session.exec(
        select(EmailAccount).where(
            EmailAccount.user_id == user_uuid, EmailAccount.is_active == True
        )
    ).all()

    return {"email_accounts": accounts}


@router.post("/email-accounts")
async def create_email_account(
    user_id: int = Query(..., description="Telegram user ID"),
    email: str = Query(..., description="Email address"),
    bank_name: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """
    Add a new email account for monitoring
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    account = EmailAccount(
        user_id=user_uuid,
        email=email,
        bank_name=bank_name,
        sync_enabled=False,  # User must enable after setup
    )

    session.add(account)
    session.commit()
    session.refresh(account)

    return {"message": "Email account added successfully", "account": account}
