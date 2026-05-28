from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import TokenOut, UserLogin, UserOut, UserRegister

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(body: UserRegister, db: AsyncSession = Depends(get_db)) -> User:
    existing: User | None = await db.scalar(
        select(User).where(
            (User.email == body.email) | (User.username == body.username)
        )
    )
    if existing:
        detail = (
            "Email already registered"
            if existing.email == body.email
            else "Username already taken"
        )
        raise HTTPException(status_code=400, detail=detail)

    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    await db.flush()  # UUID assigned
    return user
    # Commit done in get_db afterwards


@router.post("/login", response_model=TokenOut)
async def login(body: UserLogin, db: AsyncSession = Depends(get_db)) -> TokenOut:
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
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return TokenOut(access_token=create_access_token(subject=user.id))
