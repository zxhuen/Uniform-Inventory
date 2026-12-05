from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.category import Category
    from app.models.course import Course
    from app.models.inventory import Inventory
    from app.models.inventory_movement import InventoryMovement
    from app.models.product_price_history import ProductPriceHistory
    from app.models.sales_order_item import SalesOrderItem
    from app.models.size import Size
    from app.models.stock_order_item import StockOrderItem


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id"), nullable=False
    )
    course_id: Mapped[int | None] = mapped_column(ForeignKey("courses.id"))
    sku: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(Text)
    gender: Mapped[str | None] = mapped_column(String(20))
    size_id: Mapped[int | None] = mapped_column(ForeignKey("sizes.id"))
    color: Mapped[str | None] = mapped_column(String(50))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    category: Mapped[Category] = relationship(back_populates="products")
    course: Mapped[Course | None] = relationship(back_populates="products")
    size: Mapped[Size | None] = relationship(back_populates="products")
    price_history: Mapped[list[ProductPriceHistory]] = relationship(
        back_populates="product"
    )
    inventory: Mapped[Inventory | None] = relationship(back_populates="product")
    sales_order_items: Mapped[list[SalesOrderItem]] = relationship(
        back_populates="product"
    )
    stock_order_items: Mapped[list[StockOrderItem]] = relationship(
        back_populates="product"
    )
    inventory_movements: Mapped[list[InventoryMovement]] = relationship(
        back_populates="product"
    )
