from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authorized_group
from app.db.session import get_db
from app.models.group import Group
from app.schemas.balance import (
    CurrencyBalances,
    CurrencyTransfers,
    Transfer,
    UserBalance,
)
from app.services import balance_service

router = APIRouter(prefix="/groups/{group_id}", tags=["balances"])


def _to_currency_transfers(by_currency: dict[str, list]) -> list[CurrencyTransfers]:
    """Transaction and PairwiseDebt are structurally identical dataclasses
    (from_user, to_user, amount), so both convert to Transfer the same way."""
    return [
        CurrencyTransfers(
            currency=currency,
            transfers=[
                Transfer(from_user=t.from_user, to_user=t.to_user, amount=t.amount)
                for t in items
            ],
        )
        for currency, items in by_currency.items()
    ]


@router.get("/balances", response_model=list[CurrencyBalances])
async def get_balances(
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
):
    """Net balance per member, per currency. Members with no expense
    activity are omitted rather than listed with a zero balance."""
    balances = await balance_service.get_group_balances(db, group)
    return [
        CurrencyBalances(
            currency=currency,
            balances=[
                UserBalance(user_id=user_id, amount=amount)
                for user_id, amount in user_balances.items()
            ],
        )
        for currency, user_balances in balances.items()
    ]


@router.get("/settlement", response_model=list[CurrencyTransfers])
async def get_settlement(
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
):
    """Minimized set of payments that settles the group, per currency.
    Fewer payments than /debts, but a payment may go to someone the payer
    never directly shared an expense with."""
    plan = await balance_service.get_settlement_plan(db, group)
    return _to_currency_transfers(plan)


@router.get("/debts", response_model=list[CurrencyTransfers])
async def get_debts(
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
):
    """Direct debts between each pair of members, per currency. More
    payments than /settlement, but each one traces back to an expense the
    two actually shared."""
    debts = await balance_service.get_pairwise_debts(db, group)
    return _to_currency_transfers(debts)
