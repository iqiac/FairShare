import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.expense import SplitType


class PayerIn(BaseModel):
    user_id: uuid.UUID
    amount_paid: int = Field(gt=0, description="Cents")


class ShareIn(BaseModel):
    user_id: uuid.UUID
    value: int = Field(
        description="Cents for exact, basis points (0-10000) for percentage"
    )


class ExpenseCreate(BaseModel):
    group_id: uuid.UUID
    description: str = Field(min_length=1, max_length=255)
    amount: int = Field(gt=0, description="Total in cents")
    currency: str = Field(default="CHF", min_length=3, max_length=3)
    split_type: SplitType

    payers: list[PayerIn]

    # Required for EQUAL (list of user_ids), ignored otherwise
    participant_ids: list[uuid.UUID] | None = None
    # Required for EXACT and PERCENTAGE, ignored for EQUAL
    shares: list[ShareIn] | None = None

    @field_validator("payers")
    @classmethod
    def payers_not_empty(cls, v: list[PayerIn]) -> list[PayerIn]:
        if not v:
            raise ValueError("At least one payer is required")
        return v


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
    payers: list[PayerIn]
    shares: list[ShareOut]
