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
from app.schemas.user import TokenOut, UserLogin, UserRegister


async def create(db: AsyncSession, body: UserRegister) -> User:
    existing: User | None = await db.scalar(
        select(User).where(
            (User.email == body.email) | (User.username == body.username)
        )
    )
    if existing:
        if existing.email == body.email:
            raise EmailAlreadyRegisteredError()
        raise UsernameTakenError()

    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    await db.flush()  # UUID assigned
    return user
    # Commit done in get_db afterwards


async def authenticate(db: AsyncSession, body: UserLogin) -> TokenOut:
    user: User | None = await db.scalar(
        select(User).where(
            (User.email == body.identifier) | (User.username == body.identifier)
        )
    )
    if (
        not user
        or not user.is_active
        or not verify_password(body.password, user.hashed_password)
    ):
        raise InvalidCredentialsError()

    return TokenOut(access_token=create_access_token(subject=user.id))


async def get_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    return await db.scalar(select(User).where(User.id == user_id))
