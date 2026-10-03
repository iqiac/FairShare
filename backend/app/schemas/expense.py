import typing
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.expense import SplitType


class PayerIn(BaseModel):
    user_id: uuid.UUID
    amount_paid: int = Field(gt=0, description="Cents")


class ShareIn(BaseModel):
    user_id: uuid.UUID
    value: int = Field(
        ge=0, description="Cents for exact, basis points (0-10000) for percentage"
    )


class ExpenseCreate(BaseModel):
    description: str = Field(min_length=1, max_length=255)
    amount: int = Field(gt=0, description="Total in cents")
    currency: str = Field(default="CHF", pattern=r"^[A-Z]{3}$")
    split_type: SplitType

    payers: list[PayerIn] = Field(min_length=1)

    # Required for EQUAL (list of user_ids), ignored otherwise
    participant_ids: list[uuid.UUID] | None = None
    # Required for EXACT and PERCENTAGE, ignored for EQUAL
    shares: list[ShareIn] | None = None

    @field_validator("currency", mode="before")
    @classmethod
    def uppercase_currency(cls, v):
        return v.upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def no_duplicate_users(self) -> typing.Self:
        user_lists = {
            "payers": [p.user_id for p in self.payers],
            "participant_ids": self.participant_ids or [],
            "shares": [s.user_id for s in self.shares or []],
        }
        for field, user_ids in user_lists.items():
            if len(user_ids) != len(set(user_ids)):
                raise ValueError(f"Duplicate user in {field}")
        return self


class PayerOut(BaseModel):
    model_config = {"from_attributes": True}
    user_id: uuid.UUID
    amount_paid: int


class ShareOut(BaseModel):
    model_config = {"from_attributes": True}
    user_id: uuid.UUID
    amount_owed: int


class ExpenseOut(BaseModel):
    model_config = {"from_attributes": True}
    id: uuid.UUID
    group_id: uuid.UUID
    description: str
    amount: int
    currency: str
    split_type: SplitType
    created_by: uuid.UUID
    created_at: datetime
    payers: list[PayerOut]
    shares: list[ShareOut]
