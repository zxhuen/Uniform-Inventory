from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.models import FulfillmentStatus, PaymentStatus
from app.modules.Categories.category_schema import CategoryResponse
from app.modules.courses.courses_schema import CourseResponse
from app.modules.products.products_schema import ProductResponse
from app.modules.size.size_schema import SizeResponse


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


class SalesProductResponse(ProductResponse):
    """Active product with its category and size details loaded."""

    category: CategoryResponse
    size: SizeResponse | None = None


class SalesProductOptionsResponse(BaseModel):
    """Filter values available from active products."""

    categories: list[CategoryResponse]
    sizes: list[SizeResponse]
    courses: list[CourseResponse]
    genders: list[str]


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


class StudentResponse(BaseModel):
    student_id: int
    course_id: int
    last_name: str
    first_name: str
    middle_initial: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SalesOrderUserResponse(BaseModel):
    id: UUID
    email: str
    display_name: str
    avatar_url: str | None = None

    model_config = {"from_attributes": True}


class SalesOrderDetailResponse(BaseModel):
    id: UUID
    student_id: int
    created_by: UUID
    reference_number: str
    total_amount: Decimal
    payment_status: PaymentStatus
    fulfillment_status: FulfillmentStatus
    created_at: datetime
    updated_at: datetime
    paid_at: datetime | None = None
    released_at: datetime | None = None
    student: StudentResponse
    creator: SalesOrderUserResponse
    items: list[SalesOrderItemResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class SalesReleaseItemCreateSchema(BaseModel):
    product_id: int = Field(..., gt=0)
    quantity: int = Field(..., gt=0)


class SalesReleaseCreateSchema(BaseModel):
    items: list[SalesReleaseItemCreateSchema] = Field(..., min_length=1)
    notes: str | None = None

    @model_validator(mode="after")
    def product_ids_must_be_unique(self) -> "SalesReleaseCreateSchema":
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Each product_id may only appear once per release.")
        return self


class SalesReleaseItemResponse(BaseModel):
    id: int
    sales_order_item_id: int
    product_id: int
    quantity_released: int


class SalesReleaseResponse(BaseModel):
    id: UUID
    sales_order_id: UUID
    released_by: UUID
    released_at: datetime
    notes: str | None = None
    created_at: datetime
    fulfillment_status: FulfillmentStatus
    items: list[SalesReleaseItemResponse] = Field(default_factory=list)