import uuid
from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class PaymentCreate(BaseModel):
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount: int = Field(gt=0, description="Cents")
    currency: str = Field(pattern=r"^[A-Z]{3}$")

    @field_validator("currency", mode="before")
    @classmethod
    def uppercase_currency(cls, v):
        return v.upper() if isinstance(v, str) else v


class PaymentOut(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    group_id: uuid.UUID
    from_user: uuid.UUID
    to_user: uuid.UUID
    amount: int
    currency: str
    created_by: uuid.UUID
    created_at: datetime
