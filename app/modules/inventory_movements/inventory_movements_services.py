from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, InventoryMovement, Product
from app.models.enums import InventoryMovementType
from app.modules.inventory_movements.inventory_movements_schema import (
    InventoryMovementResponse,
    MovementProductResponse,
)


async def list_inventory_movements(
    db: AsyncSession,
    *,
    product_id: int | None = None,
    category_id: int | None = None,
    movement_type: InventoryMovementType | None = None,
) -> list[InventoryMovementResponse]:
    statement = (
        select(InventoryMovement, Product)
        .join(Product, Product.id == InventoryMovement.product_id)
        .join(Category, Category.id == Product.category_id)
        .order_by(
            InventoryMovement.created_at.desc(),
            InventoryMovement.id.desc(),
        )
    )
    if product_id is not None:
        statement = statement.where(InventoryMovement.product_id == product_id)
    if category_id is not None:
        statement = statement.where(Product.category_id == category_id)
    if movement_type is not None:
        statement = statement.where(
            InventoryMovement.movement_type == movement_type
        )

    result = await db.execute(statement)
    return [
        InventoryMovementResponse(
            id=movement.id,
            product_id=movement.product_id,
            movement_type=movement.movement_type,
            quantity=movement.quantity,
            stock_receipt_item_id=movement.stock_receipt_item_id,
            sales_order_item_id=movement.sales_order_item_id,
            created_by=movement.created_by,
            notes=movement.notes,
            created_at=movement.created_at,
            product=MovementProductResponse.model_validate(product),
        )
        for movement, product in result.all()
    ]