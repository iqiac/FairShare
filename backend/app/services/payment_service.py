import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidPaymentParticipantError, ValidationError
from app.models.group import Group
from app.models.payment import Payment
from app.models.user import User


async def create(
    db: AsyncSession,
    group: Group,
    current_user: User,
    *,
    from_user: uuid.UUID,
    to_user: uuid.UUID,
    amount: int,
    currency: str,
) -> Payment:
    """Record a repayment in an already authorized group.

    `group` must have members and their users loaded, as returned by
    get_authorized_group. Any member may record a payment between any two
    active members; `created_by` keeps track of who did.
    """
    # Checked here rather than left to the DB constraint, which would surface
    # as an IntegrityError and a 500 instead of a 422.
    if from_user == to_user:
        raise ValidationError("A payment needs two different users")
    if not {from_user, to_user} <= group.active_member_ids:
        raise InvalidPaymentParticipantError()

    payment = Payment(
        group_id=group.id,
        from_user=from_user,
        to_user=to_user,
        amount=amount,
        currency=currency,
        created_by=current_user.id,
    )
    db.add(payment)
    await db.flush()
    return payment


async def list_by_group(db: AsyncSession, group: Group) -> list[Payment]:
    result = await db.scalars(
        select(Payment)
        .where(Payment.group_id == group.id)
        .order_by(Payment.created_at.desc())
    )
    return list(result.all())
