from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Category,
    Course,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    Product,
    ProductPriceHistory,
    Size,
    User,
)
from app.modules.products.products_schema import ProductCreateSchema


class ProductReferenceNotFound(Exception):
    pass


async def get_products(db: AsyncSession) -> list[Product]:
    result = await db.execute(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.name, Product.id)
    )
    return list(result.scalars().all())


async def add_product(
    db: AsyncSession,
    product_data: ProductCreateSchema,
    created_by: User,
) -> Product:
    category = await db.scalar(
        select(Category).where(
            Category.id == product_data.category_id,
            Category.is_active.is_(True),
        )
    )
    if category is None:
        raise ProductReferenceNotFound(
            f"Active category with id {product_data.category_id} was not found."
        )

    if product_data.course_id is not None:
        course = await db.scalar(
            select(Course).where(
                Course.id == product_data.course_id,
                Course.is_active.is_(True),
            )
        )
        if course is None:
            raise ProductReferenceNotFound(
                f"Active course with id {product_data.course_id} was not found."
            )

    if product_data.size_id is not None:
        size = await db.scalar(
            select(Size).where(
                Size.id == product_data.size_id,
                Size.is_active.is_(True),
            )
        )
        if size is None:
            raise ProductReferenceNotFound(
                f"Active size with id {product_data.size_id} was not found."
            )

    product = Product(
        category_id=product_data.category_id,
        course_id=product_data.course_id,
        name=product_data.name,
        description=product_data.description,
        gender=product_data.gender,
        size_id=product_data.size_id,
        unit_price=product_data.unit_price,
    )

    try:
        db.add(product)
        await db.flush()

        db.add_all(
            [
                Inventory(product_id=product.id),
                ProductPriceHistory(
                    product_id=product.id,
                    price=product_data.unit_price,
                    effective_from=datetime.now(timezone.utc),
                    effective_until=None,
                ),
                InventoryMovement(
                    product_id=product.id,
                    movement_type=InventoryMovementType.adjustment,
                    quantity=0,
                    created_by=created_by.id,
                    notes="Initial inventory initialized to zero.",
                ),
            ]
        )
        await db.flush()
        await db.refresh(product)
        await db.commit()
    except SQLAlchemyError:
        await db.rollback()
        raise

    return product