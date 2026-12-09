from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum as SqlEnum, ForeignKey, Uuid, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import StockOrderStatus

if TYPE_CHECKING:
    from app.models.stock_order_item import StockOrderItem
    from app.models.stock_receipt import StockReceipt
    from app.models.user import User


class StockOrder(Base):
    __tablename__ = "stock_orders"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    reference_number: Mapped[UUID] = mapped_column(
        Uuid, unique=True, nullable=False, default=uuid4
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[StockOrderStatus] = mapped_column(
        SqlEnum(
            StockOrderStatus,
            name="stock_order_status",
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        server_default=text("'ordered'"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    ordered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    creator: Mapped[User] = relationship(
        back_populates="stock_orders_created", foreign_keys=[created_by]
    )
    items: Mapped[list[StockOrderItem]] = relationship(back_populates="stock_order")
    receipts: Mapped[list[StockReceipt]] = relationship(back_populates="stock_order")
