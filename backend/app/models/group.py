from __future__ import annotations  # Lazy evaluation for type annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.user import User


class Group(Base):
    __tablename__ = "groups"

    id: Mapped[uuid.UUID] = mapped_column(
        primary_key=True,
        default=uuid.uuid7,
    )
    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    admin_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),  # Block delete of admin
        nullable=False,
        index=True,
    )
    invite_token: Mapped[uuid.UUID] = mapped_column(
        unique=True,
        index=True,
        default=uuid.uuid7,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    admin: Mapped[User] = relationship(
        foreign_keys=[admin_id],
        back_populates="owned_groups",  # Sync attributes on both sides of relationship
    )
    members: Mapped[list[GroupMember]] = relationship(
        back_populates="group",
        cascade="all, delete-orphan",  # Delete all Groupmember rows of Group also in DB
        passive_deletes=True,  # Delete members without loading from DB, trust cascade
    )

    @property
    def active_member_ids(self) -> set[uuid.UUID]:
        """Requires members and their users loaded, as get_authorized_group does."""
        return {m.user_id for m in self.members if m.user.is_active}

    def __repr__(self) -> str:
        return f"<Group id={self.id} name={self.name!r}>"


class GroupMember(Base):
    __tablename__ = "group_members"

    group_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("groups.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    group: Mapped[Group] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="group_memberships")

    @property
    def username(self) -> str:
        return self.user.username

    def __repr__(self) -> str:
        return f"<GroupMember group_id={self.group_id} user_id={self.user_id}>"
