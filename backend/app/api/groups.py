import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.group import Group, GroupMember
from app.models.user import User
from app.schemas.group import GroupCreate, GroupDetail, GroupOut, MemberOut

router = APIRouter(prefix="/groups", tags=["groups"])


# --------------------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------------------


async def get_group_or_404(db: AsyncSession, group_id: uuid.UUID) -> Group:
    group = await db.scalar(select(Group).where(Group.id == group_id))
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Group not found"
        )
    return group


async def require_member(
    db: AsyncSession,
    group_id: uuid.UUID,
    user_id: uuid.UUID,
) -> GroupMember:
    member: GroupMember | None = await db.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group_id, GroupMember.user_id == user_id
        )
    )
    if not member:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this group"
        )
    return member


# --------------------------------------------------------------------------------------
# Endpoints
# --------------------------------------------------------------------------------------


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    body: GroupCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    group = Group(name=body.name, admin_id=current_user.id)
    db.add(group)
    await db.flush()  # Populate group.id before adding membership

    member = GroupMember(group_id=group.id, user_id=current_user.id)
    db.add(member)

    return group


@router.get("", response_model=list[GroupOut])
async def list_groups(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Group]:
    result = await db.scalars(
        select(Group)
        .join(GroupMember, GroupMember.group_id == Group.id)
        .where(GroupMember.user_id == current_user.id)
        .order_by(Group.created_at.desc())
    )
    return list(result.all())


@router.get("/{group_id}", response_model=GroupDetail)
async def get_group(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GroupDetail:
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
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Group not found"
        )

    return GroupDetail(
        id=group.id,
        name=group.name,
        admin_id=group.admin_id,
        invite_token=group.invite_token,
        created_at=group.created_at,
        members=[
            MemberOut(
                user_id=m.user_id,
                username=m.user.username,
                joined_at=m.joined_at,
            )
            for m in group.members
        ],
    )


@router.post("/{group_id}/invite/regenerate", response_model=GroupOut)
async def regenerate_invite_token(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    group = await get_group_or_404(db, group_id)
    if group.admin_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the group admin can regenerate the invite link",
        )

    group.invite_token = uuid.uuid7()
    return group


@router.post(
    "/join/{invite_token}",
    response_model=GroupOut,
    status_code=status.HTTP_201_CREATED,
)
async def join_group(
    invite_token: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    group: Group | None = await db.scalar(
        select(Group).where(Group.invite_token == invite_token)
    )
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Invalid invite link",
        )

    # Check if already a member
    existing: GroupMember | None = await db.scalar(
        select(GroupMember).where(
            GroupMember.group_id == group.id, GroupMember.user_id == current_user.id
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Already a member of this group",
        )

    member = GroupMember(group_id=group.id, user_id=current_user.id)
    db.add(member)

    return group


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_group(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    group = await get_group_or_404(db, group_id)
    if group.admin_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the group admin can delete this group",
        )

    await db.delete(group)
