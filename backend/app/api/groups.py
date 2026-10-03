import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_authorized_group, get_current_user
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User
from app.schemas.group import GroupCreate, GroupDetail, GroupOut
from app.services import group_service

router = APIRouter(prefix="/groups", tags=["groups"])


@router.post("", response_model=GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(
    body: GroupCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    return await group_service.create(db, body.name, current_user)


@router.get("", response_model=list[GroupOut])
async def list_groups(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Group]:
    return await group_service.get_user_groups(db, current_user)


@router.get("/{group_id}", response_model=GroupDetail)
async def get_group(group: Group = Depends(get_authorized_group)) -> Group:
    return group


@router.post("/{group_id}/invite/regenerate", response_model=GroupOut)
async def regenerate_invite_token(
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
) -> Group:
    return group_service.regenerate_invite_token(group, current_user)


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
    db: AsyncSession = Depends(get_db),
    group: Group = Depends(get_authorized_group),
    current_user: User = Depends(get_current_user),
) -> None:
    await group_service.delete(db, group, current_user)
