from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Integer,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import InventoryMovementType

if TYPE_CHECKING:
    from app.models.product_variant import ProductVariant
    from app.models.sales_order_item import SalesOrderItem
    from app.models.stock_receipt_item import StockReceiptItem
    from app.models.user import User


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    product_variant_id: Mapped[int] = mapped_column(
        ForeignKey("product_variants.id"), nullable=False
    )
    movement_type: Mapped[InventoryMovementType] = mapped_column(
        SqlEnum(
            InventoryMovementType,
            name="inventory_movement_type",
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_receipt_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("stock_receipt_items.id")
    )
    sales_order_item_id: Mapped[int | None] = mapped_column(
        ForeignKey("sales_order_items.id")
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    product_variant: Mapped[ProductVariant] = relationship(
        back_populates="inventory_movements"
    )
    stock_receipt_item: Mapped[StockReceiptItem | None] = relationship(
        back_populates="inventory_movements"
    )
    sales_order_item: Mapped[SalesOrderItem | None] = relationship(
        back_populates="inventory_movements"
    )
    creator: Mapped[User] = relationship(
        back_populates="inventory_movements_created", foreign_keys=[created_by]
    )
