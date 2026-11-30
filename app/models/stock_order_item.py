from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.product_variant import ProductVariant
    from app.models.stock_order import StockOrder
    from app.models.stock_receipt_item import StockReceiptItem


class StockOrderItem(Base):
    __tablename__ = "stock_order_items"
    __table_args__ = (
        Index(
            "ix_stock_order_items_order_variant",
            "stock_order_id",
            "product_variant_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    stock_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("stock_orders.id"), nullable=False
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("product_variants.id"), nullable=False
    )
    ordered_quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    stock_order: Mapped[StockOrder] = relationship(back_populates="items")
    product_variant: Mapped[ProductVariant] = relationship(
        back_populates="stock_order_items"
    )
    receipt_items: Mapped[list[StockReceiptItem]] = relationship(
        back_populates="stock_order_item"
    )
