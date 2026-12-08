from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Category,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    Product,
    User,
)
from app.modules.inventory.inventory_schema import (
    AddStockSchema,
    InventoryProductResponse,
    InventoryResponse,
)
from app.modules.products.products_schema import ProductResponse


class InventoryProductNotFound(Exception):
    pass


class InventoryRecordNotFound(Exception):
    pass


async def list_inventory(
    db: AsyncSession,
    category_id: int | None = None,
) -> list[InventoryProductResponse]:
    statement = (
        select(Product, Inventory)
        .join(Inventory, Inventory.product_id == Product.id)
        .join(Category, Category.id == Product.category_id)
        .where(
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
        .order_by(Product.name, Product.id)
    )
    if category_id is not None:
        statement = statement.where(Product.category_id == category_id)

    result = await db.execute(statement)
    return [
        InventoryProductResponse(
            product=ProductResponse.model_validate(product),
            inventory=InventoryResponse.model_validate(inventory),
        )
        for product, inventory in result.all()
    ]


async def add_stock(
    db: AsyncSession,
    stock_data: AddStockSchema,
    created_by: User,
) -> Inventory:
    try:
        product = await db.scalar(
            select(Product)
            .where(
                Product.id == stock_data.product_id,
                Product.is_active.is_(True),
            )
            .with_for_update()
        )
        if product is None:
            raise InventoryProductNotFound(
                f"Active product with id {stock_data.product_id} was not found."
            )

        inventory = await db.scalar(
            select(Inventory)
            .where(Inventory.product_id == product.id)
            .with_for_update()
        )
        if inventory is None:
            raise InventoryRecordNotFound(
                f"Inventory record for product {product.id} was not found."
            )

        inventory.on_hand_quantity += stock_data.quantity
        db.add(
            InventoryMovement(
                product_id=product.id,
                movement_type=InventoryMovementType.stock_in,
                quantity=stock_data.quantity,
                created_by=created_by.id,
                notes=stock_data.notes,
            )
        )

        await db.flush()
        await db.refresh(inventory)
        await db.commit()
        
        return inventory
    except (InventoryProductNotFound, InventoryRecordNotFound):
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise