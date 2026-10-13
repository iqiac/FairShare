import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authorized_group, get_current_user
from app.db.session import get_db
from app.models.group import Group
from app.models.payment import Payment
from app.models.user import User
from app.schemas.payment import PaymentCreate, PaymentOut
from app.services import payment_service

router = APIRouter(prefix="/groups/{group_id}/payments", tags=["payments"])


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
async def create_payment(
    body: PaymentCreate,
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
) -> Payment:
    return await payment_service.create(
        db,
        group,
        current_user,
        from_user=body.from_user,
        to_user=body.to_user,
        amount=body.amount,
        currency=body.currency,
    )


@router.get("", response_model=list[PaymentOut])
async def list_payments(
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
) -> list[Payment]:
    return await payment_service.list_by_group(db, group)


@router.delete("/{payment_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_payment(
    payment_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
) -> None:
    await payment_service.delete(db, group, current_user, payment_id)
