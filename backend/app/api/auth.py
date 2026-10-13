from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import AUTH_COOKIE, create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.user import TokenOut, UserLogin, UserOut, UserRegister
from app.services import user_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def register(body: UserRegister, db: AsyncSession = Depends(get_db)) -> User:
    return await user_service.create(
        db, username=body.username, email=body.email, password=body.password
    )


@router.post("/login", response_model=TokenOut)
async def login(body: UserLogin, db: AsyncSession = Depends(get_db)) -> TokenOut:
    user = await user_service.authenticate(
        db, identifier=body.identifier, password=body.password
    )
    return TokenOut(access_token=create_access_token(subject=user.id))


@router.post("/session", response_model=UserOut)
async def create_session(
    body: UserLogin, response: Response, db: AsyncSession = Depends(get_db)
) -> User:
    """Session cookie for browsers. The token is never in the body,
    so page scripts can't read it."""
    user = await user_service.authenticate(
        db, identifier=body.identifier, password=body.password
    )
    response.set_cookie(
        key=AUTH_COOKIE,
        value=create_access_token(subject=user.id),
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response) -> None:
    response.delete_cookie(
        key=AUTH_COOKIE,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite="strict",
    )
