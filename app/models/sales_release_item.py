from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.sales_order_item import SalesOrderItem
    from app.models.sales_release import SalesRelease


class SalesReleaseItem(Base):
    __tablename__ = "sales_release_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sales_release_id: Mapped[UUID] = mapped_column(
        ForeignKey("sales_releases.id"), nullable=False
    )
    sales_order_item_id: Mapped[int] = mapped_column(
        ForeignKey("sales_order_items.id"), nullable=False
    )
    quantity_released: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sales_release: Mapped[SalesRelease] = relationship(back_populates="items")
    sales_order_item: Mapped[SalesOrderItem] = relationship(
        back_populates="release_items"
    )
