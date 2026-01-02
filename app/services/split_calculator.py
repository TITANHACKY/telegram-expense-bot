"""
Split calculator service - Business logic for expense splits
"""

from sqlmodel import Session
from typing import List, Dict
from decimal import Decimal
import uuid

from app.models.split import ExpenseSplit, SplitParticipant


class SplitCalculator:
    """Service for calculating and managing expense splits"""

    @staticmethod
    def create_equal_split(
        session: Session,
        user_id: uuid.UUID,
        total_amount: Decimal,
        description: str,
        participants: List[Dict],  # [{"name": "Alice", "friend_id": uuid}, ...]
        paid_by_user: bool = True,
    ) -> ExpenseSplit:
        """
        Create an equal split among participants
        """
        num_participants = len(participants) + 1  # +1 for user
        share_amount = total_amount / num_participants

        # Create split
        split = ExpenseSplit(
            user_id=user_id,
            total_amount=total_amount,
            description=description,
            paid_by_user=paid_by_user,
            split_method="equal",
        )
        session.add(split)
        session.flush()  # Get split.id without committing

        # Add user as participant
        user_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="self",
            participant_id=user_id,
            participant_name="You",
            share_amount=share_amount,
            paid_amount=total_amount if paid_by_user else Decimal(0),
            status="settled" if paid_by_user else "pending",
        )
        session.add(user_participant)

        # Add other participants
        for participant in participants:
            part = SplitParticipant(
                expense_split_id=split.id,
                participant_type="friend",
                participant_id=participant.get("friend_id"),
                participant_name=participant["name"],
                share_amount=share_amount,
                paid_amount=Decimal(0),
                status="pending",
            )
            session.add(part)

        session.commit()
        session.refresh(split)

        return split

    @staticmethod
    def create_unequal_split(
        session: Session,
        user_id: uuid.UUID,
        total_amount: Decimal,
        description: str,
        participants: List[Dict],  # [{"name": "Alice", "amount": 500}, ...]
        user_share: Decimal,
        paid_by_user: bool = True,
    ) -> ExpenseSplit:
        """
        Create an unequal split with custom amounts
        """
        # Validate total
        participant_total = (
            sum(Decimal(str(p["amount"])) for p in participants) + user_share
        )
        if participant_total != total_amount:
            raise ValueError(
                f"Share amounts ({participant_total}) don't match total ({total_amount})"
            )

        # Create split
        split = ExpenseSplit(
            user_id=user_id,
            total_amount=total_amount,
            description=description,
            paid_by_user=paid_by_user,
            split_method="unequal",
        )
        session.add(split)
        session.flush()

        # Add user
        user_participant = SplitParticipant(
            expense_split_id=split.id,
            participant_type="self",
            participant_id=user_id,
            participant_name="You",
            share_amount=user_share,
            paid_amount=total_amount if paid_by_user else Decimal(0),
            status="settled" if paid_by_user else "pending",
        )
        session.add(user_participant)

        # Add participants
        for participant in participants:
            part = SplitParticipant(
                expense_split_id=split.id,
                participant_type="friend",
                participant_id=participant.get("friend_id"),
                participant_name=participant["name"],
                share_amount=Decimal(str(participant["amount"])),
                paid_amount=Decimal(0),
                status="pending",
            )
            session.add(part)

        session.commit()
        session.refresh(split)

        return split

    @staticmethod
    def settle_participant(
        session: Session, participant_id: uuid.UUID, amount: Decimal
    ) -> SplitParticipant:
        """
        Record payment from a participant
        """
        participant = session.get(SplitParticipant, participant_id)
        if not participant:
            raise ValueError("Participant not found")

        participant.paid_amount += amount

        # Update status
        if participant.paid_amount >= participant.share_amount:
            participant.status = "settled"
        elif participant.paid_amount > 0:
            participant.status = "partial"

        session.add(participant)
        session.commit()
        session.refresh(participant)

        return participant

    @staticmethod
    def get_split_summary(session: Session, split_id: uuid.UUID) -> Dict:
        """
        Get summary of a split with all participants
        """
        split = session.get(ExpenseSplit, split_id)
        if not split:
            raise ValueError("Split not found")

        participants = (
            session.query(SplitParticipant)
            .filter(SplitParticipant.expense_split_id == split_id)
            .all()
        )

        pending = [p for p in participants if p.status == "pending"]
        settled = [p for p in participants if p.status == "settled"]

        return {
            "split": split,
            "participants": participants,
            "pending_count": len(pending),
            "settled_count": len(settled),
            "total_pending": sum(p.share_amount - p.paid_amount for p in pending),
        }
