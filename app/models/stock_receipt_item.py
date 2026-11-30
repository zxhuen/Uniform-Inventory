from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Integer, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.inventory_movement import InventoryMovement
    from app.models.stock_order_item import StockOrderItem
    from app.models.stock_receipt import StockReceipt


class StockReceiptItem(Base):
    __tablename__ = "stock_receipt_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_receipt_id: Mapped[UUID] = mapped_column(
        ForeignKey("stock_receipts.id"), nullable=False
    )
    stock_order_item_id: Mapped[int] = mapped_column(
        ForeignKey("stock_order_items.id"), nullable=False
    )
    received_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    stock_receipt: Mapped[StockReceipt] = relationship(back_populates="items")
    stock_order_item: Mapped[StockOrderItem] = relationship(
        back_populates="receipt_items"
    )
    inventory_movements: Mapped[list[InventoryMovement]] = relationship(
        back_populates="stock_receipt_item"
    )
