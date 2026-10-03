from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.group import Group, GroupMember
from app.models.user import User


async def build_user(db: AsyncSession, suffix: str = "a") -> User:
    user = User(
        username=f"user_{suffix}",
        email=f"user_{suffix}@example.com",
        hashed_password="not-a-real-hash",
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


async def build_group(
    db: AsyncSession, admin: User, extra_members: list[User] | None = None
) -> Group:
    group = Group(name="Test Group", admin_id=admin.id)
    db.add(group)
    await db.flush()  # Populate group.id before adding membership rows

    db.add(GroupMember(group_id=group.id, user_id=admin.id))
    for member in extra_members or []:
        db.add(GroupMember(group_id=group.id, user_id=member.id))
    await db.flush()

    # Same shape get_authorized_group returns: members with their users loaded
    result = await db.scalars(
        select(Group)
        .where(Group.id == group.id)
        .options(selectinload(Group.members).selectinload(GroupMember.user))
        .execution_options(populate_existing=True)
    )
    return result.one()
