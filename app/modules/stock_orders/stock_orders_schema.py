from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import StockOrderStatus


class StockOrderItemCreateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(gt=0, strict=True)
    ordered_quantity: int = Field(gt=0, strict=True)
    unit_cost: Decimal = Field(ge=0, max_digits=10, decimal_places=2)


class StockOrderCreateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[StockOrderItemCreateSchema] = Field(min_length=1)

    @model_validator(mode="after")
    def product_ids_must_be_unique(self) -> "StockOrderCreateSchema":
        product_ids = [item.product_id for item in self.items]
        if len(product_ids) != len(set(product_ids)):
            raise ValueError("Each product_id may only appear once per stock order.")
        return self


class StockOrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_order_id: UUID
    product_id: int
    ordered_quantity: int
    unit_cost: Decimal
    created_at: datetime


class StockOrderCreateResponse(BaseModel):
    id: UUID
    reference_number: UUID
    created_by: UUID
    status: StockOrderStatus
    ordered_at: datetime
    updated_at: datetime
    items: list[StockOrderItemResponse]


class StockOrderProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    course_id: int | None
    name: str
    description: str | None
    gender: str | None
    size_id: int | None
    unit_price: Decimal
    is_active: bool


class StockOrderItemDetailResponse(StockOrderItemResponse):
    product: StockOrderProductResponse


class StockOrderReadResponse(BaseModel):
    id: UUID
    reference_number: UUID
    created_by: UUID
    status: StockOrderStatus
    ordered_at: datetime
    updated_at: datetime
    items: list[StockOrderItemDetailResponse]


class StockOrderCategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None


class OrderableProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    course_id: int | None
    name: str
    description: str | None
    gender: str | None
    size_id: int | None
    unit_price: Decimal
    category: StockOrderCategoryResponse
