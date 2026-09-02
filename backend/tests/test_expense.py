import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ExpenseNotFoundError,
    GroupNotFoundError,
    InvalidExpenseParticipantError,
    ValidationError,
)
from app.models.expense import SplitType
from app.models.group import Group, GroupMember
from app.models.user import User
from app.services import expense_service
from app.services.expense_service import (
    PayerInput,
    ShareInput,
)


async def make_user(db: AsyncSession, suffix: str) -> User:
    user = User(
        username=f"user_{suffix}",
        email=f"user_{suffix}@example.com",
        hashed_password="not-a-real-hash",
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


async def make_group(
    db: AsyncSession, admin: User, extra_members: list[User] | None = None
) -> Group:
    group = Group(name="Test Group", admin_id=admin.id)
    db.add(group)
    await db.flush()

    db.add(GroupMember(group_id=group.id, user_id=admin.id))
    for member in extra_members or []:
        db.add(GroupMember(group_id=group.id, user_id=member.id))
    await db.flush()

    return group


def ids(n: int) -> list[uuid.UUID]:
    return [uuid.uuid7() for _ in range(n)]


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
    payers = [PayerInput(uuid.uuid4(), amount) for amount in paid]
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
    shares = [ShareInput(uuid.uuid4(), amount) for amount in amounts]
    if should_raise:
        with pytest.raises(ValidationError, match=match):
            expense_service.validate_exact_shares(shares, total_amount=total)
    else:
        expense_service.validate_exact_shares(
            shares, total_amount=total
        )  # should not raise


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
    shares = [ShareInput(uuid.uuid4(), bp) for bp in basis_points]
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
    shares = [ShareInput(uuid.uuid4(), bp) for bp in basis_points]

    with pytest.raises(ValidationError, match=match):
        expense_service.compute_percentage_shares(shares, total_amount=1000)


# --------------------------------------------------------------------------------------
# build_shares
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("split_type", "kwargs", "expected_total"),
    [
        (SplitType.EQUAL, {"participant_ids": ids(2)}, 1000),
        (
            SplitType.EXACT,
            {
                "raw_shares": [
                    ShareInput(uuid.uuid4(), 400),
                    ShareInput(uuid.uuid4(), 600),
                ]
            },
            1000,
        ),
        (
            SplitType.PERCENTAGE,
            {
                "raw_shares": [
                    ShareInput(uuid.uuid4(), 5000),
                    ShareInput(uuid.uuid4(), 5000),
                ]
            },
            1000,
        ),
    ],
)
def test_build_shares_dispatches_by_split_type(split_type, kwargs, expected_total):
    result = expense_service.build_shares(split_type, total_amount=1000, **kwargs)

    assert sum(s.value for s in result) == expected_total


def test_build_shares_exact_invalid_raises():
    raw = [ShareInput(uuid.uuid4(), 400), ShareInput(uuid.uuid4(), 500)]

    with pytest.raises(ValidationError):
        expense_service.build_shares(SplitType.EXACT, total_amount=1000, raw_shares=raw)


# --------------------------------------------------------------------------------------
# create() - happy paths per split type
# --------------------------------------------------------------------------------------


def equal_kwargs(admin_id: uuid.UUID, member_id: uuid.UUID) -> dict:
    return dict(
        payers=[PayerInput(user_id=admin_id, amount_paid=1000)],
        participant_ids=[admin_id, member_id],
    )


def exact_kwargs(admin_id: uuid.UUID, member_id: uuid.UUID) -> dict:
    return dict(
        payers=[PayerInput(user_id=admin_id, amount_paid=1000)],
        raw_shares=[
            ShareInput(user_id=admin_id, value=400),
            ShareInput(user_id=member_id, value=600),
        ],
    )


def percentage_kwargs(admin_id: uuid.UUID, member_id: uuid.UUID) -> dict:
    return dict(
        payers=[PayerInput(user_id=admin_id, amount_paid=1000)],
        raw_shares=[
            ShareInput(user_id=admin_id, value=5000),
            ShareInput(user_id=member_id, value=5000),
        ],
    )


@pytest.mark.parametrize(
    ("split_type", "build_kwargs", "expected_admin", "expected_member"),
    [
        (SplitType.EQUAL, equal_kwargs, 500, 500),
        (SplitType.EXACT, exact_kwargs, 400, 600),
        (SplitType.PERCENTAGE, percentage_kwargs, 500, 500),
    ],
    ids=["equal", "exact", "percentage"],
)
async def test_create_expense_split_types_persist_correctly(
    db_session: AsyncSession, split_type, build_kwargs, expected_admin, expected_member
):
    admin = await make_user(db_session, "a")
    member = await make_user(db_session, "b")
    group = await make_group(db_session, admin, extra_members=[member])

    expense = await expense_service.create(
        db_session,
        group_id=group.id,
        current_user=admin,
        description="Shared expense",
        amount=1000,
        currency="CHF",
        split_type=split_type,
        **build_kwargs(admin.id, member.id),
    )

    assert expense.amount == 1000
    assert expense.group_id == group.id
    assert expense.created_by == admin.id

    # Confirm db.refresh(attribute_names=["payers", "shares"]) actually populated
    # these relationships - accessing them here without an extra query/await would
    # raise a layzy-load error on an AsyncSession if refresh hadn't worked
    assert len(expense.payers) == 1
    assert expense.payers[0].amount_paid == 1000

    shares_by_user = {s.user_id: s.amount_owed for s in expense.shares}
    assert shares_by_user[admin.id] == expected_admin
    assert shares_by_user[member.id] == expected_member
    assert sum(shares_by_user.values()) == 1000


# --------------------------------------------------------------------------------------
# create() - participant/payer must be a group member
# --------------------------------------------------------------------------------------


def bad_payer_kwargs(admin_id: uuid.UUID, outsider_id: uuid.UUID) -> dict:
    return dict(
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=outsider_id, amount_paid=1000)],
        participant_ids=[admin_id],
    )


def bad_equal_participant_kwargs(admin_id: uuid.UUID, outsider_id: uuid.UUID) -> dict:
    return dict(
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=admin_id, amount_paid=1000)],
        participant_ids=[admin_id, outsider_id],
    )


def bad_exact_share_kwargs(admin_id: uuid.UUID, outsider_id: uuid.UUID) -> dict:
    return dict(
        split_type=SplitType.EXACT,
        payers=[PayerInput(user_id=admin_id, amount_paid=1000)],
        raw_shares=[
            ShareInput(user_id=admin_id, value=500),
            ShareInput(user_id=outsider_id, value=500),
        ],
    )


@pytest.mark.parametrize(
    "build_kwargs",
    [bad_payer_kwargs, bad_equal_participant_kwargs, bad_exact_share_kwargs],
    ids=["payer_not_member", "equal_participant_not_member", "exact_share_not_member"],
)
async def test_create_expense_non_member_involved_raises(
    db_session: AsyncSession, build_kwargs
):
    admin = await make_user(db_session, "a")
    outsider = await make_user(db_session, "c")
    group = await make_group(db_session, admin)

    with pytest.raises(InvalidExpenseParticipantError):
        await expense_service.create(
            db_session,
            group_id=group.id,
            current_user=admin,
            description="Bad expense",
            amount=1000,
            currency="CHF",
            **build_kwargs(admin.id, outsider.id),
        )


# --------------------------------------------------------------------------------------
# create() - authorization and propagated validation errors
# --------------------------------------------------------------------------------------


async def test_create_expense_not_member_raises(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    outsider = await make_user(db_session, "c")
    group = await make_group(db_session, admin)

    with pytest.raises(GroupNotFoundError):
        await expense_service.create(
            db_session,
            group_id=group.id,
            current_user=outsider,
            description="Sneaky",
            amount=1000,
            currency="CHF",
            split_type=SplitType.EQUAL,
            payers=[PayerInput(user_id=admin.id, amount_paid=1000)],
            participant_ids=[admin.id],
        )


async def test_create_expense_nonexistent_group_raises(db_session: AsyncSession):
    admin = await make_user(db_session, "a")

    with pytest.raises(GroupNotFoundError):
        await expense_service.create(
            db_session,
            group_id=uuid.uuid7(),
            current_user=admin,
            description="Ghost group",
            amount=1000,
            currency="CHF",
            split_type=SplitType.EQUAL,
            payers=[PayerInput(user_id=admin.id, amount_paid=1000)],
            participant_ids=[admin.id],
        )


async def test_create_expense_payer_sum_mismatch_raises(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    group = await make_group(db_session, admin)

    with pytest.raises(ValidationError, match="must sum to"):
        await expense_service.create(
            db_session,
            group_id=group.id,
            current_user=admin,
            description="Mismatch",
            amount=1000,
            currency="CHF",
            split_type=SplitType.EQUAL,
            payers=[PayerInput(user_id=admin.id, amount_paid=999)],
            participant_ids=[admin.id],
        )


# --------------------------------------------------------------------------------------
# get_by_id()
# --------------------------------------------------------------------------------------


async def test_get_by_id_returns_expense(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    group = await make_group(db_session, admin)
    created = await expense_service.create(
        db_session,
        group_id=group.id,
        current_user=admin,
        description="Fetch me",
        amount=500,
        currency="CHF",
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=admin.id, amount_paid=500)],
        participant_ids=[admin.id],
    )

    fetched = await expense_service.get_by_id(db_session, created.id)

    assert fetched.id == created.id
    assert fetched.description == "Fetch me"


async def test_get_by_id_nonexistent_raises(db_session: AsyncSession):
    with pytest.raises(ExpenseNotFoundError):
        await expense_service.get_by_id(db_session, uuid.uuid4())


# --------------------------------------------------------------------------------------
# list_by_group()
# --------------------------------------------------------------------------------------


async def test_list_by_group_orders_newest_first(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    group = await make_group(db_session, admin)

    older = await expense_service.create(
        db_session,
        group_id=group.id,
        current_user=admin,
        description="Older",
        amount=100,
        currency="CHF",
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=admin.id, amount_paid=100)],
        participant_ids=[admin.id],
    )
    # Force a clearly earlier timestamp so ordering is deterministic regardless
    # of how fast the two create() calls execute back-to-back.
    older.created_at = datetime.now(UTC) - timedelta(minutes=5)
    await db_session.flush()

    newer = await expense_service.create(
        db_session,
        group_id=group.id,
        current_user=admin,
        description="Newer",
        amount=200,
        currency="CHF",
        split_type=SplitType.EQUAL,
        payers=[PayerInput(user_id=admin.id, amount_paid=200)],
        participant_ids=[admin.id],
    )

    result = await expense_service.list_by_group(db_session, group.id, admin)

    assert [e.id for e in result] == [newer.id, older.id]


async def test_list_by_group_empty_when_no_expenses(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    group = await make_group(db_session, admin)

    result = await expense_service.list_by_group(db_session, group.id, admin)

    assert result == []


async def test_list_by_group_non_member_raises(db_session: AsyncSession):
    admin = await make_user(db_session, "a")
    outsider = await make_user(db_session, "c")
    group = await make_group(db_session, admin)

    with pytest.raises(GroupNotFoundError):
        await expense_service.list_by_group(db_session, group.id, outsider)
