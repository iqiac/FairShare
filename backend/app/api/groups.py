import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User
from app.schemas.group import GroupCreate, GroupDetail, GroupOut, MemberOut
from app.services import group_service

router = APIRouter(prefix="/groups", tags=["groups"])


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    body: GroupCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    return await group_service.create(db, body, current_user)


@router.get("", response_model=list[GroupOut])
async def list_groups(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Group]:
    return await group_service.get_user_groups(db, current_user)


@router.get("/{group_id}", response_model=GroupDetail)
async def get_group(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> GroupDetail:
    group = await group_service.get_detail(db, group_id, current_user)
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
    return await group_service.regenerate_invite_token(db, group_id, current_user)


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
    return await group_service.join(db, invite_token, current_user)


@router.delete("/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_group(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    await group_service.delete(db, group_id, current_user)
