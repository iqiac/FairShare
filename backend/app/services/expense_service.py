import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    ExpenseNotFoundError,
    InvalidExpenseParticipantError,
    NotCreatorOrAdminError,
    ValidationError,
)
from app.models.expense import Expense, ExpensePayer, ExpenseShare, SplitType
from app.models.group import Group
from app.models.user import User


@dataclass
class PayerInput:
    user_id: uuid.UUID
    amount_paid: int  # cents


@dataclass
class ShareInput:
    user_id: uuid.UUID
    # cents for exact, basis points (0-10000) for percentage, ignored for equal
    value: int


# --------------------------------------------------------------------------------------
# Pure calculation functions (no db access)
# --------------------------------------------------------------------------------------


def validate_payers(payers: list[PayerInput], total_amount: int) -> None:
    if not payers:
        raise ValidationError("At least one payer is required")
    paid_sum = sum(p.amount_paid for p in payers)
    if paid_sum != total_amount:
        raise ValidationError(
            f"Payer amounts ({paid_sum}) must sum to expense total ({total_amount})"
        )


def compute_equal_shares(
    user_ids: list[uuid.UUID], total_amount: int
) -> list[ShareInput]:
    """
    Split total_amount evenly across user_ids in integer cents.
    Remainder cents are distributed one-by-one to first N users,
    so the sum always equals total_amount exactly.
    """
    if not user_ids:
        raise ValidationError("At least one participant is required for equal split")

    n = len(user_ids)
    base = total_amount // n
    remainder = total_amount % n

    shares = []
    for i, uid in enumerate(user_ids):
        amount = base + (1 if i < remainder else 0)
        shares.append(ShareInput(user_id=uid, value=amount))
    return shares


def validate_exact_shares(shares: list[ShareInput], total_amount: int) -> None:
    if not shares:
        raise ValidationError("At least one share is required")
    share_sum = sum(s.value for s in shares)
    if share_sum != total_amount:
        raise ValidationError(
            f"Exact shares ({share_sum}) must sum to expense total ({total_amount})"
        )


def compute_percentage_shares(
    shares: list[ShareInput], total_amount: int
) -> list[ShareInput]:
    """
    shares[i].value is basis points (10000 = 100%, 2500 = 25%).
    Must sum to exactly 10000. Converts to cents using largest remainder
    method (Hamilton's method): each share gets floor(total * bp / 10000),
    then leftover cents go to whichever shares had the largest fractional
    remainder from that division - i.e. whoever was rounded down the most.
    """
    if not shares:
        raise ValidationError("At least one share is required")

    bp_sum = sum(s.value for s in shares)
    if bp_sum != 10000:
        raise ValidationError(f"Percentages must sum to 100% (got {bp_sum / 100}%)")

    scaled = [total_amount * s.value for s in shares]
    floors = [v // 10000 for v in scaled]
    remainders = [v % 10000 for v in scaled]

    leftover = total_amount - sum(floors)

    # Largest fractional remainder first
    order = sorted(range(len(shares)), key=lambda i: remainders[i], reverse=True)

    result = [
        ShareInput(user_id=s.user_id, value=floors[i]) for i, s in enumerate(shares)
    ]
    for i in range(leftover):
        result[order[i]].value += 1

    return result


def build_shares(
    split_type: SplitType,
    total_amount: int,
    participant_ids: list[uuid.UUID] | None = None,
    raw_shares: list[ShareInput] | None = None,
) -> list[ShareInput]:
    """Single entry point for split math - dispatches by split type."""
    match split_type:
        case SplitType.EQUAL:
            return compute_equal_shares(participant_ids or [], total_amount)
        case SplitType.EXACT:
            validate_exact_shares(raw_shares or [], total_amount)
            return raw_shares or []
        case SplitType.PERCENTAGE:
            return compute_percentage_shares(raw_shares or [], total_amount)


# --------------------------------------------------------------------------------------
# DB-aware functions (persistence) - callers pass an already authorized Group
# --------------------------------------------------------------------------------------


def _assert_participants_are_active_members(
    group: Group,
    payers: list[PayerInput],
    participant_ids: list[uuid.UUID] | None,
    raw_shares: list[ShareInput] | None,
) -> None:
    active_member_ids = group.active_member_ids
    involved = {p.user_id for p in payers}
    involved |= set(participant_ids or [])
    involved |= {s.user_id for s in (raw_shares or [])}
    if not involved <= active_member_ids:
        raise InvalidExpenseParticipantError()


async def create(
    db: AsyncSession,
    group: Group,
    current_user: User,
    description: str,
    amount: int,
    currency: str,
    split_type: SplitType,
    payers: list[PayerInput],
    participant_ids: list[uuid.UUID] | None = None,
    raw_shares: list[ShareInput] | None = None,
) -> Expense:
    """Create an expense in an already authorized group.

    `group` must have `members` and each member's `user` loaded (as returned
    by get_authorized_group), since every payer and participant is checked
    against the group's active members.
    """
    _assert_participants_are_active_members(group, payers, participant_ids, raw_shares)

    validate_payers(payers, amount)
    computed_shares = build_shares(
        split_type=split_type,
        total_amount=amount,
        participant_ids=participant_ids,
        raw_shares=raw_shares,
    )

    expense = Expense(
        group_id=group.id,
        description=description,
        amount=amount,
        currency=currency,
        split_type=split_type,
        created_by=current_user.id,
    )
    expense.payers = [
        ExpensePayer(user_id=p.user_id, amount_paid=p.amount_paid) for p in payers
    ]
    expense.shares = [
        ExpenseShare(user_id=s.user_id, amount_owed=s.value) for s in computed_shares
    ]

    db.add(expense)
    await db.flush()
    await db.refresh(expense, attribute_names=["payers", "shares"])
    return expense


async def delete(
    db: AsyncSession, group: Group, current_user: User, expense_id: uuid.UUID
) -> None:
    """Delete an expense from an already authorized group. Only its creator
    or the group admin may; payers and shares cascade with it."""
    expense = await db.scalar(
        select(Expense).where(Expense.id == expense_id, Expense.group_id == group.id)
    )
    if not expense:
        raise ExpenseNotFoundError()
    if current_user.id not in (expense.created_by, group.admin_id):
        raise NotCreatorOrAdminError

    await db.delete(expense)
    await db.flush()


async def list_by_group(db: AsyncSession, group: Group) -> list[Expense]:
    result = await db.scalars(
        select(Expense)
        .where(Expense.group_id == group.id)
        .options(selectinload(Expense.payers), selectinload(Expense.shares))
        .order_by(Expense.created_at.desc())
    )
    return list(result.all())
