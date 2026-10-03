import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    UsernameTakenError,
)
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User


async def create(db: AsyncSession, *, username: str, email: str, password: str) -> User:
    existing: User | None = await db.scalar(
        select(User).where((User.email == email) | (User.username == username))
    )
    if existing:
        if existing.email == email:
            raise EmailAlreadyRegisteredError()
        raise UsernameTakenError()

    user = User(
        username=username,
        email=email,
        hashed_password=hash_password(password),
    )
    db.add(user)
    await db.flush()  # UUID assigned
    return user
    # Commit done in get_db afterwards


async def authenticate(db: AsyncSession, *, identifier: str, password: str) -> str:
    """Verify credentials and return a signed access token."""
    user: User | None = await db.scalar(
        select(User).where((User.email == identifier) | (User.username == identifier))
    )
    if (
        not user
        or not user.is_active
        or not verify_password(password, user.hashed_password)
    ):
        raise InvalidCredentialsError()

    return create_access_token(subject=user.id)


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(select(User).where(User.id == user_id))
