from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.models.enums import InventoryMovementType
from app.modules.products.products_schema import ProductResponse


class MovementProductResponse(ProductResponse):
    pass


class InventoryMovementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: int
    movement_type: InventoryMovementType
    quantity: int
    stock_receipt_item_id: int | None
    sales_order_item_id: int | None
    created_by: UUID
    notes: str | None
    created_at: datetime
    product: MovementProductResponse