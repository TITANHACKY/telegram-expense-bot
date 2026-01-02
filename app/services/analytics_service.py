"""
Analytics service - Business logic for spending analytics
"""

from sqlmodel import Session, select, func
from typing import Dict, List
from datetime import datetime, timedelta
from decimal import Decimal
import uuid

from app.models.transaction import Transaction, TransactionCategory


class AnalyticsService:
    """Service for analytics and reporting"""

    @staticmethod
    def get_spending_summary(
        session: Session, user_id: uuid.UUID, start_date: datetime, end_date: datetime
    ) -> Dict:
        """
        Get comprehensive spending summary for date range
        Includes: Regular transactions + Split shares + Peer transactions
        """
        from app.models.split import ExpenseSplit, SplitParticipant
        from app.models.friend import PeerTransaction

        # 1. Regular transactions (exclude transfers, loan repayments, EMI payments)
        transactions = session.exec(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
                Transaction.deleted_at.is_(None),
                Transaction.exclude_from_spending
                == False,  # Exclude non-spending transactions
            )
        ).all()

        regular_debit = sum(
            t.amount
            for t in transactions
            if t.transaction_type == "debit" and t.amount is not None
        )
        regular_credit = sum(
            t.amount
            for t in transactions
            if t.transaction_type == "credit" and t.amount is not None
        )
        regular_count = len(transactions)

        # 2. Split transactions (user's share only)
        splits = session.exec(
            select(ExpenseSplit).where(
                ExpenseSplit.user_id == user_id,
                ExpenseSplit.created_at >= start_date,
                ExpenseSplit.created_at <= end_date,
            )
        ).all()

        split_debit = Decimal(0)
        split_count = 0
        for split in splits:
            user_participant = session.exec(
                select(SplitParticipant).where(
                    SplitParticipant.expense_split_id == split.id,
                    SplitParticipant.participant_type == "self",
                )
            ).first()

            if user_participant:
                split_debit += user_participant.share_amount
                split_count += 1

        # 3. Peer transactions
        peer_txns = session.exec(
            select(PeerTransaction).where(
                PeerTransaction.user_id == user_id,
                PeerTransaction.transaction_date >= start_date,
                PeerTransaction.transaction_date <= end_date,
            )
        ).all()

        # Lend = money out (debit), Borrow = money in (credit)
        peer_lent = sum(t.amount for t in peer_txns if t.transaction_type == "lend")
        peer_borrowed = sum(
            t.amount for t in peer_txns if t.transaction_type == "borrow"
        )
        peer_count = len(peer_txns)

        # Aggregate totals
        total_debit = float(regular_debit + split_debit + peer_lent)
        total_credit = float(regular_credit + peer_borrowed)
        total_count = regular_count + split_count + peer_count
        net = total_credit - total_debit

        return {
            "period": {"start": start_date, "end": end_date},
            "total_debit": total_debit,
            "total_credit": total_credit,
            "net": net,
            "transaction_count": total_count,
            "average_transaction": (
                (total_debit / total_count) if total_count > 0 else 0
            ),
            "breakdown": {
                "regular_expenses": float(regular_debit),
                "regular_income": float(regular_credit),
                "split_expenses": float(split_debit),
                "money_lent": float(peer_lent),
                "money_borrowed": float(peer_borrowed),
            },
        }

    def get_spending_by_category(
        self, user_id: uuid.UUID, start_date: datetime = None, end_date: datetime = None
    ) -> List[Dict]:
        """
        Get spending breakdown by category
        """
        from sqlalchemy import func
        from app.models.transaction import TransactionCategory

        query = (
            select(
                TransactionCategory.category_name,
                func.coalesce(func.sum(Transaction.amount), 0).label("total_amount"),
                func.count(Transaction.id).label("transaction_count"),
            )
            .outerjoin(
                Transaction,
                (Transaction.category_id == TransactionCategory.id)
                & (Transaction.user_id == user_id)
                & (Transaction.transaction_type == "debit")
                & (Transaction.deleted_at.is_(None)),
            )
            .where(TransactionCategory.user_id == user_id)
        )

        if start_date:
            query = query.where(Transaction.transaction_date >= start_date)
        if end_date:
            query = query.where(Transaction.transaction_date <= end_date)

        query = query.group_by(TransactionCategory.category_name)

        results = self.session.exec(query).all()

        return [
            {
                "category": row.category_name,
                "total_amount": float(row.total_amount),
                "transaction_count": row.transaction_count,
            }
            for row in results
        ]

        # Group by category
        category_totals = {}
        for t in transactions:
            category = t.category_id or "uncategorized"
            category_totals[category] = (
                category_totals.get(category, Decimal(0)) + t.amount
            )

        return [
            {"category": cat, "total": float(total)}
            for cat, total in category_totals.items()
        ]

    @staticmethod
    def get_monthly_trend(
        session: Session, user_id: uuid.UUID, months: int = 6
    ) -> List[Dict]:
        """
        Get monthly spending trend
        """
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=months * 30)

        transactions = session.exec(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start_date,
                Transaction.transaction_type == "debit",
                Transaction.deleted_at.is_(None),
            )
        ).all()

        # Group by month
        monthly_data = {}
        for t in transactions:
            month_key = t.transaction_date.strftime("%Y-%m")
            monthly_data[month_key] = monthly_data.get(month_key, Decimal(0)) + t.amount

        return [
            {"month": month, "total": float(total)}
            for month, total in sorted(monthly_data.items())
        ]

    @staticmethod
    def get_top_merchants(
        session: Session,
        user_id: uuid.UUID,
        start_date: datetime,
        end_date: datetime,
        limit: int = 10,
    ) -> List[Dict]:
        """
        Get top spending merchants
        """
        transactions = session.exec(
            select(Transaction).where(
                Transaction.user_id == user_id,
                Transaction.transaction_date >= start_date,
                Transaction.transaction_date <= end_date,
                Transaction.transaction_type == "debit",
                Transaction.deleted_at.is_(None),
            )
        ).all()

        # Group by merchant
        merchant_data = {}
        for t in transactions:
            merchant = t.merchant
            if merchant not in merchant_data:
                merchant_data[merchant] = {"count": 0, "total": Decimal(0)}
            merchant_data[merchant]["count"] += 1
            merchant_data[merchant]["total"] += t.amount

        # Sort by total and limit
        sorted_merchants = sorted(
            merchant_data.items(), key=lambda x: x[1]["total"], reverse=True
        )[:limit]

        return [
            {
                "merchant": merchant,
                "count": data["count"],
                "total": float(data["total"]),
            }
            for merchant, data in sorted_merchants
        ]
