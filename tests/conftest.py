"""
Test configuration and fixtures
"""

import pytest
from sqlmodel import Session, create_engine
from sqlmodel.pool import StaticPool

from app.database import get_session
from app.models import *


@pytest.fixture(name="session")
def session_fixture():
    """
    Create a test database session
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    SQLModel.metadata.create_all(engine)

    with Session(engine) as session:
        yield session


@pytest.fixture
def sample_user(session: Session):
    """
    Create a sample user for testing
    """
    user = User(
        telegram_id=123456789, username="testuser", first_name="Test", last_name="User"
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user
