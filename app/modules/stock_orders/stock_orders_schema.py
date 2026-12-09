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


class StockOrderReceiveItemSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stock_order_item_id: int = Field(gt=0, strict=True)
    received_quantity: int = Field(gt=0, strict=True)


class StockOrderReceiveSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[StockOrderReceiveItemSchema] = Field(min_length=1)
    notes: str | None = None

    @model_validator(mode="after")
    def stock_order_item_ids_must_be_unique(self) -> "StockOrderReceiveSchema":
        item_ids = [item.stock_order_item_id for item in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("Each stock_order_item_id may only appear once.")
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
    received_quantity: int
    remaining_quantity: int
    product: StockOrderProductResponse


class StockReceiptItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stock_receipt_id: UUID
    stock_order_item_id: int
    received_quantity: int
    created_at: datetime


class StockReceiptResponse(BaseModel):
    id: UUID
    stock_order_id: UUID
    reference_number: str | None
    received_by: UUID
    received_at: datetime
    notes: str | None
    created_at: datetime
    items: list[StockReceiptItemResponse]


class StockOrderReadResponse(BaseModel):
    id: UUID
    reference_number: UUID
    created_by: UUID
    status: StockOrderStatus
    ordered_at: datetime
    updated_at: datetime
    items: list[StockOrderItemDetailResponse]
    receipts: list[StockReceiptResponse] = Field(default_factory=list)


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
