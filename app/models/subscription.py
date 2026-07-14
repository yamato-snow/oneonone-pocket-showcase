"""
1on1ポケット - Subscription Model (サブスクリプション)
"""
import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company


class Subscription(Base, TimestampMixin):
    """
    サブスクリプションモデル

    各会社の課金状態を管理。
    plan: free / standard / premium
    billing_status: active / past_due / canceled
    """

    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    plan: Mapped[str] = mapped_column(
        String(20),
        default="free",
        nullable=False,
    )  # free, standard, premium
    billing_status: Mapped[str] = mapped_column(
        String(20),
        default="active",
        nullable=False,
    )  # active, past_due, canceled
    current_period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    current_period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # リレーション
    company: Mapped["Company"] = relationship("Company", back_populates="subscription")

    def __repr__(self) -> str:
        return f"<Subscription(id={self.id}, plan={self.plan}, status={self.billing_status})>"
