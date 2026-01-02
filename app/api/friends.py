"""
Friends and Peer Transactions API routes
"""

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select, func
from typing import Optional
from decimal import Decimal
from datetime import datetime
import uuid

from app.database import get_session
from app.models.friend import Friend, PeerTransaction
from app.services.user_service import get_user_uuid
from fastapi import HTTPException

router = APIRouter()


@router.get("/")
async def get_friends(
    user_id: int = Query(..., description="Telegram user ID"),
    session: Session = Depends(get_session),
):
    """
    Get user's friends list
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    friends = session.exec(select(Friend).where(Friend.user_id == user_uuid)).all()

    return {"friends": friends}


@router.post("/")
async def create_friend(
    user_id: int = Query(..., description="Telegram user ID"),
    friend_name: str = Query(..., description="Friend's name"),
    friend_phone: Optional[str] = None,
    friend_upi: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """
    Add a new friend
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    friend = Friend(
        user_id=user_uuid,
        friend_name=friend_name,
        friend_phone=friend_phone,
        friend_upi=friend_upi,
    )

    session.add(friend)
    session.commit()
    session.refresh(friend)

    return {"message": "Friend added successfully", "friend": friend}


@router.get("/balances")
async def get_friend_balances(
    user_id: int = Query(..., description="Telegram user ID"),
    session: Session = Depends(get_session),
):
    """
    Get balance summary with all friends
    Shows who owes you money and whom you owe
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    # Get all friends for this user
    friends = session.exec(select(Friend).where(Friend.user_id == user_uuid)).all()

    balances = []
    for friend in friends:
        # Calculate balance: positive means they owe you, negative means you owe them
        lent = session.exec(
            select(func.sum(PeerTransaction.amount)).where(
                PeerTransaction.user_id == user_uuid,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.transaction_type == "lend",
                PeerTransaction.settled == False,
            )
        ).one() or Decimal(0)

        borrowed = session.exec(
            select(func.sum(PeerTransaction.amount)).where(
                PeerTransaction.user_id == user_uuid,
                PeerTransaction.friend_id == friend.id,
                PeerTransaction.transaction_type == "borrow",
                PeerTransaction.settled == False,
            )
        ).one() or Decimal(0)

        balance = lent - borrowed
        if balance != 0:
            balances.append(
                {
                    "friend_id": friend.id,
                    "friend_name": friend.friend_name,
                    "balance": balance,
                    "status": "owes_you" if balance > 0 else "you_owe",
                }
            )

    return {"balances": balances}


@router.post("/peer-transactions")
async def create_peer_transaction(
    user_id: int = Query(..., description="Telegram user ID"),
    friend_id: uuid.UUID = Query(..., description="Friend ID"),
    transaction_type: str = Query(..., description="'lend' or 'borrow'"),
    amount: Decimal = Query(..., description="Amount"),
    description: str = Query(..., description="Reason/description"),
    session: Session = Depends(get_session),
):
    """
    Record a borrow or lend transaction
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    peer_transaction = PeerTransaction(
        user_id=user_uuid,
        friend_id=friend_id,
        transaction_type=transaction_type,
        amount=amount,
        description=description,
        transaction_date=datetime.utcnow(),
    )

    session.add(peer_transaction)
    session.commit()
    session.refresh(peer_transaction)

    return {
        "message": f"{'Lend' if transaction_type == 'lend' else 'Borrow'} recorded successfully",
        "transaction": peer_transaction,
    }


@router.get("/peer-transactions")
async def get_peer_transactions(
    user_id: int = Query(..., description="Telegram user ID"),
    friend_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
    session: Session = Depends(get_session),
):
    """
    Get peer transactions with optional filters
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    query = select(PeerTransaction).where(PeerTransaction.user_id == user_uuid)

    if friend_id:
        query = query.where(PeerTransaction.friend_id == friend_id)
    if status:
        query = query.where(PeerTransaction.status == status)

    query = query.order_by(PeerTransaction.transaction_date.desc())

    transactions = session.exec(query).all()

    return {"peer_transactions": transactions}
