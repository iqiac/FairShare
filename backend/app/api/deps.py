import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import InvalidCredentialsError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.group import Group
from app.models.user import User
from app.services import group_service, user_service

bearer = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    token = credentials.credentials
    user_id = decode_access_token(token)
    if not user_id:
        raise InvalidCredentialsError()

    # Check on is_active every time
    user = await user_service.get_by_id(db, user_id)
    if not user or not user.is_active:
        raise InvalidCredentialsError()

    return user


async def get_authorized_group(
    group_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Group:
    """Resolve a group the current user is a member of.

    Services trust that any Group they receive came from here and skip the
    membership check themselves, so group-scoped routes must use this
    dependency rather than loading the group directly.

    Non-members get 404, the same as for a nonexistent group, so the
    response never confirms that a group exists.
    """
    return await group_service.get_detail(db, group_id, current_user)
