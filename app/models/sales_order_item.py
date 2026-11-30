from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.inventory_movement import InventoryMovement
    from app.models.product_variant import ProductVariant
    from app.models.sales_order import SalesOrder
    from app.models.sales_release_item import SalesReleaseItem


class SalesOrderItem(Base):
    __tablename__ = "sales_order_items"
    __table_args__ = (
        Index(
            "ix_sales_order_items_order_variant",
            "sales_order_id",
            "product_variant_id",
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sales_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=False
    )
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("product_variants.id"), nullable=False
    )
    product_name_snapshot: Mapped[str] = mapped_column(String(150), nullable=False)
    sku_snapshot: Mapped[str] = mapped_column(String(100), nullable=False)
    strand_snapshot: Mapped[str | None] = mapped_column(String(50))
    gender_snapshot: Mapped[str | None] = mapped_column(String(20))
    size_snapshot: Mapped[str | None] = mapped_column(String(10))
    unit_price_snapshot: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    sales_order: Mapped[SalesOrder] = relationship(back_populates="items")
    product_variant: Mapped[ProductVariant] = relationship(
        back_populates="sales_order_items"
    )
    release_items: Mapped[list[SalesReleaseItem]] = relationship(
        back_populates="sales_order_item"
    )
    inventory_movements: Mapped[list[InventoryMovement]] = relationship(
        back_populates="sales_order_item"
    )
