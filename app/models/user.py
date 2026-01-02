"""
User model - Telegram bot users
"""

from sqlmodel import SQLModel, Field
from typing import Optional, List
from datetime import datetime
import uuid

if False:  # TYPE_CHECKING
    from app.models.credit_card import CreditCard
    from app.models.transaction import Transaction
    from app.models.friend import Friend


class User(SQLModel, table=True):
    """User table - stores Telegram bot users"""

    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    telegram_id: int = Field(unique=True, index=True, description="Telegram user ID")
    username: Optional[str] = Field(default=None, description="Telegram username")
    first_name: str = Field(description="User's first name from Telegram")
    last_name: Optional[str] = Field(default=None, description="User's last name")

    # Settings
    timezone: str = Field(default="UTC", description="User's timezone")
    default_currency: str = Field(
        default="INR", max_length=3, description="Default currency"
    )
    language: str = Field(default="en", max_length=2, description="Interface language")

    # Status
    is_active: bool = Field(default=True, description="Account active status")
    is_premium: bool = Field(default=False, description="Premium subscription status")

    # Timestamps
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_activity: Optional[datetime] = Field(
        default=None, description="Last bot interaction"
    )

    # Relationships defined as TYPE_CHECKING to avoid circular imports
    # credit_cards: List["CreditCard"] = Relationship(back_populates="user")
    # transactions: List["Transaction"] = Relationship(back_populates="user")
    # friends: List["Friend"] = Relationship(back_populates="user")
