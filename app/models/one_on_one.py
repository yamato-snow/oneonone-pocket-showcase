"""
1on1ポケット - OneOnOne Model (1on1記録)
"""
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.boss import Boss
    from app.models.employee import Employee


class OneOnOne(Base, TimestampMixin):
    """
    1on1記録モデル

    社長と社員の1on1面談記録を保存。
    ai_questions: AIが提案した質問（JSON形式）
    memo: 社長が入力したメモ
    """

    __tablename__ = "one_on_ones"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    boss_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("bosses.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    ai_questions: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )  # AIが提案した質問（JSON形式）
    memo: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )  # 社長が入力したメモ
    conducted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )  # 1on1実施日時

    # リレーション
    boss: Mapped["Boss"] = relationship("Boss", back_populates="one_on_ones")
    employee: Mapped["Employee"] = relationship("Employee", back_populates="one_on_ones")

    def __repr__(self) -> str:
        return f"<OneOnOne(id={self.id}, boss_id={self.boss_id}, employee_id={self.employee_id})>"
