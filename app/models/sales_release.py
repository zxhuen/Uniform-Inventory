from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.sales_order import SalesOrder
    from app.models.sales_release_item import SalesReleaseItem
    from app.models.user import User


class SalesRelease(Base):
    __tablename__ = "sales_releases"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    sales_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=False
    )
    released_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    released_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sales_order: Mapped[SalesOrder] = relationship(back_populates="releases")
    released_by_user: Mapped[User] = relationship(
        back_populates="sales_releases_performed", foreign_keys=[released_by]
    )
    items: Mapped[list[SalesReleaseItem]] = relationship(back_populates="sales_release")
