from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Role(str, Enum):
    EMPLOYEE = "employee"
    MANAGER = "manager"
    HR = "hr"


class User(Base):
    """Login account. The profile (name, manager, etc.) lives in `employees`."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('employee', 'manager', 'hr')", name="role_valid"),
        CheckConstraint("NOT asset_edit_access OR asset_view_access", name="asset_edit_requires_view"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)  # stored lowercase
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=Role.EMPLOYEE.value)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true")
    )
    asset_view_access: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    asset_edit_access: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    session_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    # Existing accounts start with a null status until they sign in with Microsoft.
    microsoft_verified: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Loaded together with the user so `user.name` never needs a second query.
    employee: Mapped[Optional["Employee"]] = relationship(  # noqa: F821
        back_populates="user", uselist=False, lazy="joined"
    )

    @property
    def name(self) -> Optional[str]:
        return self.employee.name if self.employee else None

    @property
    def is_super_admin(self) -> bool:
        from app.core.config import settings

        return self.email.lower() in settings.super_admin_email_set

    @property
    def can_view_assets(self) -> bool:
        return self.is_super_admin or bool(self.asset_view_access and self.employee is not None)

    @property
    def can_edit_assets(self) -> bool:
        return self.is_super_admin or bool(self.can_view_assets and self.asset_edit_access)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
