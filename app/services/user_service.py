"""
Helper utilities for user management and lookups
"""

from sqlmodel import Session, select
from typing import Optional
import uuid

from app.models.user import User


def get_user_by_telegram_id(session: Session, telegram_id: int) -> Optional[User]:
    """
    Get user by Telegram ID

    Args:
        session: Database session
        telegram_id: Telegram user ID

    Returns:
        User object or None if not found
    """
    statement = select(User).where(User.telegram_id == telegram_id)
    return session.exec(statement).first()


def get_or_create_user(
    session: Session,
    telegram_id: int,
    username: Optional[str] = None,
    first_name: str = "User",
    last_name: Optional[str] = None,
) -> User:
    """
    Get existing user or create new one

    Args:
        session: Database session
        telegram_id: Telegram user ID
        username: Telegram username
        first_name: User's first name
        last_name: User's last name

    Returns:
        User object
    """
    user = get_user_by_telegram_id(session, telegram_id)

    if not user:
        user = User(
            telegram_id=telegram_id,
            username=username,
            first_name=first_name,
            last_name=last_name,
        )
        session.add(user)
        session.commit()
        session.refresh(user)

    return user


def get_user_uuid(session: Session, telegram_id: int) -> Optional[uuid.UUID]:
    """
    Get user UUID by Telegram ID

    Args:
        session: Database session
        telegram_id: Telegram user ID

    Returns:
        User UUID or None if not found
    """
    user = get_user_by_telegram_id(session, telegram_id)
    return user.id if user else None
