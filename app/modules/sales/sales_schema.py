from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field

from app.models import FulfillmentStatus, PaymentStatus


class StudentForOrderSchema(BaseModel):
    """Student details used only when the referenced student does not exist."""

    course_id: int = Field(..., gt=0)
    last_name: str = Field(..., min_length=1, max_length=100)
    first_name: str = Field(..., min_length=1, max_length=100)
    middle_initial: str | None = Field(default=None, max_length=10)


class SalesOrderItemCreateSchema(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class SalesOrderCreateSchema(BaseModel):
    student_id: int = Field(..., gt=0)
    student: StudentForOrderSchema | None = None
    items: list[SalesOrderItemCreateSchema] = Field(..., min_length=1)


class SalesOrderItemResponse(BaseModel):
    id: int
    product_id: int
    product_name_snapshot: str
    sku_snapshot: str | None = None
    course_snapshot: str | None = None
    gender_snapshot: str | None = None
    size_snapshot: str | None = None
    color_snapshot: str | None = None
    unit_price_snapshot: Decimal
    quantity: int
    amount: Decimal

    model_config = {"from_attributes": True}


class SalesOrderResponse(BaseModel):
    id: UUID
    student_id: int
    created_by: UUID
    reference_number: str
    total_amount: Decimal
    payment_status: PaymentStatus
    fulfillment_status: FulfillmentStatus
    items: list[SalesOrderItemResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}