from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.stock_order import StockOrder
    from app.models.stock_receipt_item import StockReceiptItem
    from app.models.user import User


class StockReceipt(Base):
    __tablename__ = "stock_receipts"
    __table_args__ = (
        UniqueConstraint(
            "idempotency_key",
            name="uq_stock_receipts_idempotency_key",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    stock_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("stock_orders.id"), nullable=False
    )
    reference_number: Mapped[str | None] = mapped_column(String(50), unique=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(100))
    received_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    stock_order: Mapped[StockOrder] = relationship(back_populates="receipts")
    receiver: Mapped[User] = relationship(
        back_populates="stock_receipts_received", foreign_keys=[received_by]
    )
    items: Mapped[list[StockReceiptItem]] = relationship(
        back_populates="stock_receipt"
    )
