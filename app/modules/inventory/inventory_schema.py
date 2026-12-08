from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.products.products_schema import ProductResponse


class AddStockSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0, strict=True)
    notes: str | None = None


class InventoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    on_hand_quantity: int
    reserved_quantity: int
    reorder_level: int
    created_at: datetime
    updated_at: datetime


class InventoryProductResponse(BaseModel):
    product: ProductResponse
    inventory: InventoryResponse