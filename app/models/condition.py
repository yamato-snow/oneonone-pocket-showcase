"""
1on1ポケット - Condition Model (コンディション)
"""
import uuid
from datetime import date
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin

if TYPE_CHECKING:
    from app.models.employee import Employee


class Condition(Base, TimestampMixin):
    """
    コンディションモデル

    社員の週次コンディション報告を記録。
    level: 1=不調, 2=普通, 3=好調
    week_of: 該当週の月曜日
    """

    __tablename__ = "conditions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("employees.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    level: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )  # 1=不調, 2=普通, 3=好調
    comment: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )  # 任意の一言コメント（100文字以内）
    week_of: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        index=True,
    )  # 該当週の月曜日

    # リレーション
    employee: Mapped["Employee"] = relationship("Employee", back_populates="conditions")

    def __repr__(self) -> str:
        return f"<Condition(id={self.id}, level={self.level}, week_of={self.week_of})>"

    @property
    def level_label(self) -> str:
        """コンディションレベルのラベルを返す"""
        labels = {1: "不調", 2: "普通", 3: "好調"}
        return labels.get(self.level, "不明")

    @property
    def level_emoji(self) -> str:
        """コンディションレベルの絵文字を返す"""
        emojis = {1: "😢", 2: "😐", 3: "😊"}
        return emojis.get(self.level, "❓")
