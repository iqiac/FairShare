import uuid
from datetime import UTC, datetime, timedelta

import pytest
from helpers_db import build_group, build_user
from helpers_util import ids
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ExpenseNotFoundError, ValidationError
from app.models.expense import Expense, SplitType
from app.models.group import Group
from app.models.user import User
from app.services import expense_service
from app.services.expense_service import PayerInput, ShareInput


async def create_solo_expense(
    db: AsyncSession, group: Group, user: User, amount: int, description: str
) -> Expense:
    """Single-participant equal-split expense - the minimal valid shape."""
    return await expense_service.create(
        db,
        group=group,
        current_user=user,
        description=description,
        amount=amount,
        currency="CHF",
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=user.id, amount_paid=amount)],
        participant_ids=[user.id],
    )


# --------------------------------------------------------------------------------------
# validate_payers
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("paid", "total", "should_raise", "match"),
    [
        ([500, 500], 1000, False, None),
        ([400, 500], 1000, True, "must sum to"),
        ([], 1000, True, "At least one payer"),
    ],
)
def test_validate_payers(paid, total, should_raise, match):
    payers = [
        PayerInput(payer_id, amount)
        for payer_id, amount in zip(ids(len(paid)), paid, strict=True)
    ]
    if should_raise:
        with pytest.raises(ValidationError, match=match):
            expense_service.validate_payers(payers, total_amount=total)
    else:
        expense_service.validate_payers(payers, total_amount=total)  # should not raise


# --------------------------------------------------------------------------------------
# compute_equal_shares
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("total_amount", "n_participants", "expected"),
    [
        (1000, 4, [250, 250, 250, 250]),
        (100, 3, [34, 33, 33]),  # remainder 1 -> first user
        (101, 3, [34, 34, 33]),  # remainder 2 -> first two users
        (999, 1, [999]),  # single participant gets everything
        (0, 3, [0, 0, 0]),  # zero amount
    ],
)
def test_equal_split_expected_distribution(total_amount, n_participants, expected):
    shares = expense_service.compute_equal_shares(ids(n_participants), total_amount)

    assert [s.value for s in shares] == expected
    assert sum(s.value for s in shares) == total_amount


def test_equal_split_empty_participants_raises():
    with pytest.raises(ValidationError, match="At least one participant"):
        expense_service.compute_equal_shares([], total_amount=1000)


@pytest.mark.parametrize("total_amount", [0, 1, 7, 99, 100, 1000, 123456])
@pytest.mark.parametrize("n_participants", [1, 2, 3, 5, 7])
def test_equal_split_sum_and_spread_invariant(total_amount, n_participants):
    """No matter how odd the split, the sum must match exactly and
    no participant should differ from another by more than 1 cent."""
    shares = expense_service.compute_equal_shares(ids(n_participants), total_amount)

    assert sum(s.value for s in shares) == total_amount
    assert max(s.value for s in shares) - min(s.value for s in shares) <= 1


# --------------------------------------------------------------------------------------
# validate_exact_shares
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("amounts", "total", "should_raise", "match"),
    [
        ([300, 700], 1000, False, None),
        ([300, 600], 1000, True, "must sum to"),
        ([], 1000, True, "At least one share"),
    ],
)
def test_validate_exact_shares(amounts, total, should_raise, match):
    shares = [
        ShareInput(share_id, amount)
        for share_id, amount in zip(ids(len(amounts)), amounts, strict=True)
    ]
    if should_raise:
        with pytest.raises(ValidationError, match=match):
            expense_service.validate_exact_shares(shares, total_amount=total)
    else:
        expense_service.validate_exact_shares(shares, total_amount=total)


# --------------------------------------------------------------------------------------
# compute_percentage_shares
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("basis_points", "total_amount", "expected"),
    [
        ([3333, 3333, 3334], 100, [33, 33, 34]),
        ([5000, 5000], 1001, [501, 500]),
        ([5000, 3000, 2000], 101, [51, 30, 20]),
        ([9000, 500, 500], 10, [9, 1, 0]),
    ],
)
def test_percentage_split_expected_distribution(basis_points, total_amount, expected):
    shares = [
        ShareInput(share_id, bp)
        for share_id, bp in zip(ids(len(basis_points)), basis_points, strict=True)
    ]
    result = expense_service.compute_percentage_shares(shares, total_amount)

    assert [s.value for s in result] == expected
    assert sum(s.value for s in result) == total_amount


@pytest.mark.parametrize(
    ("basis_points", "match"),
    [
        ([5000, 4000], "must sum to 100%"),  # under 100%
        ([5000, 6000], "must sum to 100%"),  # over 100%
        ([], "At least one share"),  # empty
    ],
)
def test_percentage_split_invalid_raises(basis_points, match):
    shares = [
        ShareInput(share_id, bp)
        for share_id, bp in zip(ids(len(basis_points)), basis_points, strict=True)
    ]

    with pytest.raises(ValidationError, match=match):
        expense_service.compute_percentage_shares(shares, total_amount=1000)


# --------------------------------------------------------------------------------------
# build_shares
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("split_type", "use_participants", "values"),
    [
        (SplitType.EQUAL, True, None),
        (SplitType.EXACT, False, (400, 600)),
        (SplitType.PERCENTAGE, False, (5000, 5000)),
    ],
    ids=["equal", "exact", "percentage"],
)
def test_build_shares_dispatches_by_split_type(split_type, use_participants, values):
    a, b = ids(2)
    participant_ids = [a, b] if use_participants else None
    raw_shares = (
        None
        if use_participants
        else [ShareInput(a, values[0]), ShareInput(b, values[1])]
    )

    result = expense_service.build_shares(
        split_type,
        total_amount=1000,
        participant_ids=participant_ids,
        raw_shares=raw_shares,
    )

    assert sum(s.value for s in result) == 1000


def test_build_shares_exact_invalid_raises():
    a, b = ids(2)
    raw = [ShareInput(a, 400), ShareInput(b, 500)]

    with pytest.raises(ValidationError):
        expense_service.build_shares(SplitType.EXACT, total_amount=1000, raw_shares=raw)


# --------------------------------------------------------------------------------------
# get_by_id() - no route exposes this, so it's tested at the service level
# --------------------------------------------------------------------------------------


async def test_get_by_id_returns_expense(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)
    created = await create_solo_expense(db_session, group, user, 500, "Fetch me")

    fetched = await expense_service.get_by_id(db_session, created.id)

    assert fetched.id == created.id
    assert fetched.description == "Fetch me"


async def test_get_by_id_nonexistent_raises(db_session: AsyncSession):
    with pytest.raises(ExpenseNotFoundError):
        await expense_service.get_by_id(db_session, uuid.uuid7())


# --------------------------------------------------------------------------------------
# list_by_group() ordering - needs direct control over created_at
# --------------------------------------------------------------------------------------


async def test_list_by_group_orders_newest_first(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)

    older = await create_solo_expense(db_session, group, user, 100, "Older")
    # Force a clearly earlier timestamp so ordering is deterministic regardless
    # of how fast the two create() calls execute back-to-back.
    older.created_at = datetime.now(UTC) - timedelta(minutes=5)
    await db_session.flush()

    newer = await create_solo_expense(db_session, group, user, 200, "Newer")

    result = await expense_service.list_by_group(db_session, group)

    assert [e.id for e in result] == [newer.id, older.id]
