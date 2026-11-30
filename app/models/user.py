from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

if TYPE_CHECKING:
    from app.models.inventory_movement import InventoryMovement
    from app.models.sales_order import SalesOrder
    from app.models.sales_payment import SalesPayment
    from app.models.sales_release import SalesRelease
    from app.models.stock_order import StockOrder
    from app.models.stock_receipt import StockReceipt


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    sales_orders_created: Mapped[list[SalesOrder]] = relationship(
        back_populates="creator", foreign_keys="SalesOrder.created_by"
    )
    sales_payments_received: Mapped[list[SalesPayment]] = relationship(
        back_populates="receiver", foreign_keys="SalesPayment.received_by"
    )
    sales_releases_performed: Mapped[list[SalesRelease]] = relationship(
        back_populates="released_by_user", foreign_keys="SalesRelease.released_by"
    )
    stock_orders_created: Mapped[list[StockOrder]] = relationship(
        back_populates="creator", foreign_keys="StockOrder.created_by"
    )
    stock_receipts_received: Mapped[list[StockReceipt]] = relationship(
        back_populates="receiver", foreign_keys="StockReceipt.received_by"
    )
    inventory_movements_created: Mapped[list[InventoryMovement]] = relationship(
        back_populates="creator", foreign_keys="InventoryMovement.created_by"
    )
