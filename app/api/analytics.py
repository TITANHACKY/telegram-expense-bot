"""
Analytics API routes
"""

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select, func
from typing import Optional
from datetime import datetime, timedelta
from decimal import Decimal

from app.database import get_session
from app.models.transaction import Transaction, TransactionCategory
from app.services.user_service import get_user_uuid
from app.services.analytics_service import AnalyticsService
from fastapi import HTTPException

router = APIRouter()


@router.get("/summary")
async def get_analytics_summary(
    user_id: int = Query(..., description="Telegram user ID"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    session: Session = Depends(get_session),
):
    """
    Get spending summary and analytics
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    # Default to current month if no dates provided
    if not start_date:
        start_date = datetime.utcnow().replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )
    if not end_date:
        end_date = datetime.utcnow()

    analytics_service = AnalyticsService(session)

    # Calculate summary stats
    total_spent = analytics_service.get_total_spent(user_uuid, start_date, end_date)
    total_earned = analytics_service.get_total_earned(user_uuid, start_date, end_date)
    avg_transaction = analytics_service.get_average_transaction(
        user_uuid, start_date, end_date
    )
    transaction_count = analytics_service.get_transaction_count(
        user_uuid, start_date, end_date
    )

    return {
        "period": {"start": start_date, "end": end_date},
        "summary": {
            "total_debit": total_spent,
            "total_credit": total_earned,
            "net": total_earned - total_spent,
            "transaction_count": transaction_count,
            "average_transaction": avg_transaction,
        },
        "message": "Analytics calculation not yet fully implemented",
    }


@router.get("/category-breakdown")
async def get_category_breakdown(
    user_id: int = Query(..., description="Telegram user ID"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    session: Session = Depends(get_session),
):
    """
    Get spending breakdown by category
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    analytics_service = AnalyticsService(session)
    category_breakdown = analytics_service.get_spending_by_category(
        user_uuid, start_date, end_date
    )

    return {"categories": category_breakdown}


@router.get("/monthly-trend")
async def get_monthly_trend(
    user_id: int = Query(..., description="Telegram user ID"),
    months: int = Query(6, description="Number of months to analyze"),
    session: Session = Depends(get_session),
):
    """
    Get monthly spending trend
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    analytics_service = AnalyticsService(session)
    trends = analytics_service.get_monthly_trends(user_uuid, months)

    return {"trends": trends}


@router.get("/top-merchants")
async def get_top_merchants(
    user_id: int = Query(..., description="Telegram user ID"),
    limit: int = Query(10, description="Number of top merchants"),
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    session: Session = Depends(get_session),
):
    """
    Get top spending merchants
    """
    # Get user UUID from telegram_id
    user_uuid = get_user_uuid(session, user_id)
    if not user_uuid:
        raise HTTPException(status_code=404, detail="User not found")

    analytics_service = AnalyticsService(session)
    top_merchants = analytics_service.get_top_merchants(
        user_uuid, start_date, end_date, limit
    )

    return {"merchants": top_merchants}
