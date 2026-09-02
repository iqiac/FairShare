import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import (
    AlreadyGroupMemberError,
    GroupHasExpensesError,
    GroupNotFoundError,
    InvalidInviteTokenError,
    NotGroupAdminError,
)
from app.models.group import Group, GroupMember
from app.models.user import User
from app.schemas.group import GroupCreate


async def get_by_id(db: AsyncSession, group_id: uuid.UUID) -> Group:
    group: Group | None = await db.scalar(select(Group).where(Group.id == group_id))
    if not group:
        raise GroupNotFoundError()
    return group


async def get_user_groups(
    db: AsyncSession,
    current_user: User,
) -> list[Group]:
    result = await db.scalars(
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == current_user.id)
        .order_by(Group.created_at.desc())
    )
    return list(result.all())


async def get_detail(
    db: AsyncSession,
    group_id: uuid.UUID,
    current_user: User,
) -> Group:
    group: Group | None = await db.scalar(
        select(Group)
        .where(Group.id == group_id)
        .join(
            GroupMember,
            (GroupMember.group_id == Group.id)
            & (GroupMember.user_id == current_user.id),
        )
        .options(selectinload(Group.members).selectinload(GroupMember.user))
    )
    if not group:
        # Don't leak group existence for non-members, just say group doesnt exist
        raise GroupNotFoundError()

    return group


async def create(
    db: AsyncSession,
    body: GroupCreate,
    current_user: User,
) -> Group:
    group = Group(name=body.name, admin_id=current_user.id)
    db.add(group)
    await db.flush()  # Populate group.id before adding membership

    member = GroupMember(group_id=group.id, user_id=current_user.id)
    db.add(member)

    return group


async def join(
    db: AsyncSession,
    invite_token: uuid.UUID,
    current_user: User,
) -> Group:
    group: Group | None = await db.scalar(
        select(Group).where(Group.invite_token == invite_token)
    )
    if not group:
        raise InvalidInviteTokenError()

    # Check if already a member
    existing: GroupMember | None = await db.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group.id, GroupMember.user_id == current_user.id
        )
    )
    if existing:
        raise AlreadyGroupMemberError()

    member = GroupMember(group_id=group.id, user_id=current_user.id)
    db.add(member)

    return group


async def delete(
    db: AsyncSession,
    group_id: uuid.UUID,
    current_user: User,
) -> None:
    group = await get_by_id(db, group_id)
    if group.admin_id != current_user.id:
        raise NotGroupAdminError()

    await db.delete(group)

    # NOTE: temporary. Blocks deletion whenever ANY expense exists for the group.
    #       Replace with real balance check once the debt/balance service exists
    try:
        await db.flush()
    except IntegrityError as e:
        raise GroupHasExpensesError() from e


async def regenerate_invite_token(
    db: AsyncSession,
    group_id: uuid.UUID,
    current_user: User,
) -> Group:
    group = await get_by_id(db, group_id)
    if group.admin_id != current_user.id:
        raise NotGroupAdminError()

    group.invite_token = uuid.uuid7()
    return group
