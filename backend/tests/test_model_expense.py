from helpers_db import build_group, build_user
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense import Expense, ExpensePayer, ExpenseShare, SplitType
from app.models.group import Group
from app.models.user import User


async def build_expense(
    db: AsyncSession, group: Group, user: User, amount: int = 1000
) -> Expense:
    expense = Expense(
        group_id=group.id,
        description="Dinner",
        amount=amount,
        split_type=SplitType.EQUAL,
        created_by=user.id,
    )
    expense.payers = [ExpensePayer(user_id=user.id, amount_paid=amount)]
    expense.shares = [ExpenseShare(user_id=user.id, amount_owed=amount)]
    db.add(expense)
    await db.flush()
    return expense


async def test_expense_model_fields(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)

    expense = await build_expense(db_session, group, user)

    assert expense.id is not None
    assert expense.currency == "CHF"  # Default applied
    assert expense.created_at is not None


async def test_split_type_round_trips_as_enum(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)
    expense = await build_expense(db_session, group, user)

    await db_session.refresh(expense, attribute_names=["split_type"])

    assert expense.split_type is SplitType.EQUAL


async def test_payers_and_shares_linked_to_expense(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)

    expense = await build_expense(db_session, group, user)

    assert expense.payers[0].expense_id == expense.id
    assert expense.shares[0].expense_id == expense.id


async def test_deleting_expense_deletes_payers_and_shares(db_session: AsyncSession):
    user = await build_user(db_session)
    group = await build_group(db_session, user)
    expense = await build_expense(db_session, group, user)
    expense_id = expense.id

    await db_session.delete(expense)
    await db_session.flush()

    payers = await db_session.scalars(
        select(ExpensePayer).where(ExpensePayer.expense_id == expense_id)
    )
    shares = await db_session.scalars(
        select(ExpenseShare).where(ExpenseShare.expense_id == expense_id)
    )
    assert payers.all() == []
    assert shares.all() == []


async def test_removing_payer_from_collection_deletes_it(db_session: AsyncSession):
    """delete-orphan: a payer detached from its expense has no reason to exist."""
    user = await build_user(db_session)
    group = await build_group(db_session, user)
    expense = await build_expense(db_session, group, user)
    payer_id = expense.payers[0].id

    expense.payers.clear()
    await db_session.flush()

    assert await db_session.get(ExpensePayer, payer_id) is None


async def test_deleting_group_deletes_its_expenses(db_session: AsyncSession):
    """DB-level ON DELETE CASCADE on expenses.group_id, and from there on
    expense_payers/expense_shares. There is no Group.expenses relationship, so
    this is the database doing the work, not the ORM."""
    user = await build_user(db_session)
    group = await build_group(db_session, user)
    expense = await build_expense(db_session, group, user)
    group_id, expense_id = group.id, expense.id

    await db_session.delete(group)
    await db_session.flush()

    expenses = await db_session.scalars(
        select(Expense).where(Expense.group_id == group_id)
    )
    payers = await db_session.scalars(
        select(ExpensePayer).where(ExpensePayer.expense_id == expense_id)
    )
    shares = await db_session.scalars(
        select(ExpenseShare).where(ExpenseShare.expense_id == expense_id)
    )
    assert expenses.all() == []
    assert payers.all() == []
    assert shares.all() == []
