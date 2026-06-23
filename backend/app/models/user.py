from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.group import Group, GroupMember


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,  # Implies unique, not null, index
        default=uuid.uuid7,
    )
    username: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True,
        nullable=False,
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        Text(),  # Algorithm-agnostic
        nullable=False,
    )
    # Soft-disable flag, direct delete breaks foreign keys on expenses, groups etc.
    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),  # Python sets time when user is created
        server_default=func.now(),  # DB sets time when column value not given
        nullable=False,
    )

    # Relationships
    owned_groups: Mapped[list[Group]] = relationship(
        back_populates="admin",
        passive_deletes=True,
    )
    group_memberships: Mapped[list[GroupMember]] = relationship(
        back_populates="user",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email}>"
