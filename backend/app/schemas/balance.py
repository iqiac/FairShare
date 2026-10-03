import uuid

from pydantic import BaseModel


class UserBalance(BaseModel):
    """Net position of one user in one currency."""

    user_id: uuid.UUID
    amount: int  # cents; positive = credit, negative = debt


class CurrencyBalances(BaseModel):
    currency: str
    balances: list[UserBalance]


class Transfer(BaseModel):
    """A payment from one user to another. Amount is always positive -
    direction is carried by from_user/to_user, never by the sign"""

    from_user: uuid.UUID
    to_user: uuid.UUID
    amount: int


class CurrencyTransfers(BaseModel):
    currency: str
    transfers: list[Transfer]
