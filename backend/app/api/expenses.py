import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authorized_group, get_current_user
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User
from app.schemas.expense import ExpenseCreate, ExpenseOut
from app.services import expense_service
from app.services.expense_service import PayerInput, ShareInput

router = APIRouter(prefix="/groups/{group_id}/expenses", tags=["expenses"])


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(
    body: ExpenseCreate,
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
):
    return await expense_service.create(
        db,
        group=group,
        current_user=current_user,
        description=body.description,
        amount=body.amount,
        currency=body.currency,
        split_type=body.split_type,
        payers=[
            PayerInput(user_id=p.user_id, amount_paid=p.amount_paid)
            for p in body.payers
        ],
        participant_ids=body.participant_ids,
        raw_shares=[ShareInput(user_id=s.user_id, value=s.value) for s in body.shares]
        if body.shares
        else None,
    )


@router.get("", response_model=list[ExpenseOut])
async def list_group_expenses(
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
):
    return await expense_service.list_by_group(db, group)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(
    expense_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
) -> None:
    await expense_service.delete(db, group, current_user, expense_id)
