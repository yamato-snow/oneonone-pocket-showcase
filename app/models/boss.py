"""
1on1ポケット - Boss Model (社長/管理者)
"""
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.one_on_one import OneOnOne


class Boss(Base, TimestampMixin):
    """
    社長（管理者）モデル

    各会社のオーナー/管理者。自社テナント内の全操作権限を持つ。
    """

    __tablename__ = "bosses"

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
    firebase_uid: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    notify_type: Mapped[str] = mapped_column(
        String(20),
        default="email",
        nullable=False,
    )  # email, line
    notify_target: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )  # LINE user IDまたはメールアドレス

    # リレーション
    company: Mapped["Company"] = relationship("Company", back_populates="bosses")
    one_on_ones: Mapped[list["OneOnOne"]] = relationship(
        "OneOnOne",
        back_populates="boss",
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Boss(id={self.id}, name={self.name}, email={self.email})>"
