import uuid

from pydantic import BaseModel, ConfigDict, EmailStr


class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str


class UserLogin(BaseModel):
    identifier: str  # email or username
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # Access non-dict input

    id: uuid.UUID
    username: str
    email: str
    is_active: bool


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105 - False positive
