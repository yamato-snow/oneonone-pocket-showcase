"""
1on1ポケット - Company Model (テナント)
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.boss import Boss
    from app.models.employee import Employee
    from app.models.subscription import Subscription


class Company(Base, TimestampMixin):
    """
    会社モデル（テナント）

    マルチテナント設計の中核。各会社は独立したデータ空間を持つ。
    """

    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        nullable=False,
    )  # active, suspended, deleted
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # リレーション
    subscription: Mapped["Subscription"] = relationship(
        "Subscription",
        back_populates="company",
        uselist=False,
        cascade="all, delete-orphan",
    )
    bosses: Mapped[list["Boss"]] = relationship(
        "Boss",
        back_populates="company",
        cascade="all, delete-orphan",
    )
    employees: Mapped[list["Employee"]] = relationship(
        "Employee",
        back_populates="company",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Company(id={self.id}, name={self.name}, status={self.status})>"
