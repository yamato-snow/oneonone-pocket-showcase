"""
1on1ポケット - Employee Model (社員)
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.condition import Condition
    from app.models.one_on_one import OneOnOne


class Employee(Base, TimestampMixin):
    """
    社員モデル

    コンディション回答と自分の履歴閲覧のみ可能。
    status: invited / active / inactive
    """

    __tablename__ = "employees"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    firebase_uid: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=True,  # 招待中はnull
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="invited",
        nullable=False,
    )  # invited, active, inactive
    invited_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    joined_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # リレーション
    company: Mapped["Company"] = relationship("Company", back_populates="employees")
    conditions: Mapped[list["Condition"]] = relationship(
        "Condition",
        back_populates="employee",
        cascade="all, delete-orphan",
    )
    one_on_ones: Mapped[list["OneOnOne"]] = relationship(
        "OneOnOne",
        back_populates="employee",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Employee(id={self.id}, name={self.name}, status={self.status})>"
