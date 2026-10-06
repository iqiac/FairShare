import uuid
from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.pairwise_debt import (
    PairwiseDebt,
    attribute_expense,
    net_pairwise_debts,
)
from app.core.simplified_debt import Transaction, simplify_debts
from app.models.expense import Expense, ExpensePayer, ExpenseShare
from app.models.group import Group
from app.models.payment import Payment


async def get_group_balances(
    db: AsyncSession, group: Group
) -> dict[str, dict[uuid.UUID, int]]:
    """Net balance per user per currency for a group.

    Positive means the user is owed money, negative means they owe.
    Expenses count as paid minus owed; payments raise the sender's balance
    and lower the receiver's. Currencies are never mixed or converted.
    """
    paid_rows = await db.execute(
        select(
            ExpensePayer.user_id,
            Expense.currency,
            func.sum(ExpensePayer.amount_paid),
        )
        .join(Expense, Expense.id == ExpensePayer.expense_id)
        .where(Expense.group_id == group.id)
        .group_by(ExpensePayer.user_id, Expense.currency)
    )

    owed_rows = await db.execute(
        select(
            ExpenseShare.user_id,
            Expense.currency,
            func.sum(ExpenseShare.amount_owed),
        )
        .join(Expense, Expense.id == ExpenseShare.expense_id)
        .where(Expense.group_id == group.id)
        .group_by(ExpenseShare.user_id, Expense.currency)
    )

    sent_rows = await db.execute(
        select(Payment.from_user, Payment.currency, func.sum(Payment.amount))
        .where(Payment.group_id == group.id)
        .group_by(Payment.from_user, Payment.currency)
    )

    received_rows = await db.execute(
        select(Payment.to_user, Payment.currency, func.sum(Payment.amount))
        .where(Payment.group_id == group.id)
        .group_by(Payment.to_user, Payment.currency)
    )

    balances: dict[str, dict[uuid.UUID, int]] = defaultdict(lambda: defaultdict(int))

    for user_id, currency, total in paid_rows.all():
        balances[currency][user_id] += total
    for user_id, currency, total in owed_rows.all():
        balances[currency][user_id] -= total
    for user_id, currency, total in sent_rows.all():
        balances[currency][user_id] += total
    for user_id, currency, total in received_rows.all():
        balances[currency][user_id] -= total

    return {currency: dict(users) for currency, users in balances.items()}


async def get_settlement_plan(
    db: AsyncSession, group: Group
) -> dict[str, list[Transaction]]:
    """Minimized set of transactions to settle each currency independently.

    Fewer payments than the pairwise view, but a payment may go to someone
    the payer never directly transacted with. See get_pairwise_debts for the
    traceable view.
    """
    balances = await get_group_balances(db, group)
    return {
        currency: simplify_debts(currency_balances)
        for currency, currency_balances in balances.items()
    }


async def get_pairwise_debts(
    db: AsyncSession, group: Group
) -> dict[str, list[PairwiseDebt]]:
    """Direct debts between each pair of users, per currency.

    Unlike get_settlement_plan, every debt here traces back to actual
    expenses: you owe someone because they fronted money for something you
    shared. More transactions to settle, but each one is explainable.

    Requires the raw payer/share rows rather than net balances - net
    balances don't retain who paid for whom.
    """
    expenses = await db.scalars(
        select(Expense)
        .where(Expense.group_id == group.id)
        .options(selectinload(Expense.payers), selectinload(Expense.shares))
    )
    payments = await db.scalars(select(Payment).where(Payment.group_id == group.id))

    # Attribute each expense separately, accumulating per currency
    attributed: dict[str, dict[tuple[uuid.UUID, uuid.UUID], int]] = defaultdict(dict)

    for expense in expenses.all():
        payers = [(p.user_id, p.amount_paid) for p in expense.payers]
        shares = [(s.user_id, s.amount_owed) for s in expense.shares]
        bucket = attributed[expense.currency]

        for pair, amount in attribute_expense(payers, shares).items():
            bucket[pair] = bucket.get(pair, 0) + amount

    for payment in payments.all():
        # Recorded as the receiver now owing the sender;
        # netting against the sender's original debt then cancels it
        bucket = attributed[payment.currency]
        key = (payment.to_user, payment.from_user)
        bucket[key] = bucket.get(key, 0) + payment.amount

    return {
        currency: net_pairwise_debts(pairs) for currency, pairs in attributed.items()
    }
