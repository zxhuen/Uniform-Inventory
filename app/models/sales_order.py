from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Numeric,
    String,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import FulfillmentStatus, PaymentStatus

if TYPE_CHECKING:
    from app.models.sales_order_item import SalesOrderItem
    from app.models.sales_payment import SalesPayment
    from app.models.sales_release import SalesRelease
    from app.models.student import Student
    from app.models.user import User


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.student_id"), nullable=False
    )
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    reference_number: Mapped[str] = mapped_column(
        String(50), unique=True, nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SqlEnum(
            PaymentStatus,
            name="payment_status",
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        server_default=text("'unpaid'"),
        nullable=False,
    )
    fulfillment_status: Mapped[FulfillmentStatus] = mapped_column(
        SqlEnum(
            FulfillmentStatus,
            name="fulfillment_status",
            values_callable=lambda enum_type: [member.value for member in enum_type],
        ),
        server_default=text("'awaiting_stock'"),
        nullable=False,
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
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    student: Mapped[Student] = relationship(back_populates="sales_orders")
    creator: Mapped[User] = relationship(
        back_populates="sales_orders_created", foreign_keys=[created_by]
    )
    items: Mapped[list[SalesOrderItem]] = relationship(back_populates="sales_order")
    payments: Mapped[list[SalesPayment]] = relationship(back_populates="sales_order")
    release: Mapped[SalesRelease | None] = relationship(back_populates="sales_order")
