from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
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
from app.modules.products.products_schema import (
    ProductCreateSchema,
    ProductUpdateSchema,
)


class ProductReferenceNotFound(Exception):
    pass


class ProductNotFound(Exception):
    pass


class ProductPriceHistoryNotFound(Exception):
    pass


class ProductAlreadyExists(Exception):
    pass


class InvalidProductGender(Exception):
    pass


def _is_duplicate_course_product_name(error: IntegrityError) -> bool:
    if (
        getattr(error.orig, "sqlstate", None) == "23505"
        and getattr(error.orig, "constraint_name", None)
        == "uq_products_course_id_name"
    ):
        return True

    return (
        str(error.orig)
        == "UNIQUE constraint failed: products.course_id, products.name"
    )


async def get_products(db: AsyncSession) -> list[Product]:
    result = await db.execute(
        select(Product)
        .where(Product.is_active.is_(True))
        .order_by(Product.name, Product.id)
    )
    return list(result.scalars().all())


async def get_all_products(db: AsyncSession) -> list[Product]:
    result = await db.execute(select(Product).order_by(Product.name, Product.id))
    return list(result.scalars().all())


async def get_product_price_history(
    db: AsyncSession,
    product_id: int,
) -> list[ProductPriceHistory]:
    product = await db.get(Product, product_id)
    if product is None:
        raise ProductNotFound(f"Product with id {product_id} was not found.")

    result = await db.scalars(
        select(ProductPriceHistory)
        .where(ProductPriceHistory.product_id == product_id)
        .order_by(
            ProductPriceHistory.effective_from,
            ProductPriceHistory.id,
        )
    )
    return list(result.all())



async def add_product(
    db: AsyncSession,
    product_data: ProductCreateSchema,
    created_by: User,
) -> Product:
    if product_data.gender not in (None, "M", "F"):
        raise InvalidProductGender("gender must be 'M' or 'F'.")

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
    except IntegrityError as exc:
        await db.rollback()
        if _is_duplicate_course_product_name(exc):
            raise ProductAlreadyExists(
                f"A product named '{product_data.name}' already exists "
                f"for course {product_data.course_id}."
            ) from exc
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise

    return product


async def update_product(
    db: AsyncSession,
    product_id: int,
    product_data: ProductUpdateSchema,
) -> Product:
    if (
        "gender" in product_data.model_fields_set
        and product_data.gender not in (None, "M", "F")
    ):
        raise InvalidProductGender("gender must be 'M' or 'F'.")

    try:
        product = await db.scalar(
            select(Product)
            .where(
                Product.id == product_id,
                Product.is_active.is_(True),
            )
            .with_for_update()
        )
        if product is None:
            raise ProductNotFound(
                f"Active product with id {product_id} was not found."
            )

        if "category_id" in product_data.model_fields_set:
            category = await db.scalar(
                select(Category).where(
                    Category.id == product_data.category_id,
                    Category.is_active.is_(True),
                )
            )
            if category is None:
                raise ProductReferenceNotFound(
                    f"Active category with id {product_data.category_id} "
                    "was not found."
                )

        if (
            "course_id" in product_data.model_fields_set
            and product_data.course_id is not None
        ):
            course = await db.scalar(
                select(Course).where(
                    Course.id == product_data.course_id,
                    Course.is_active.is_(True),
                )
            )
            if course is None:
                raise ProductReferenceNotFound(
                    f"Active course with id {product_data.course_id} "
                    "was not found."
                )

        if (
            "size_id" in product_data.model_fields_set
            and product_data.size_id is not None
        ):
            size = await db.scalar(
                select(Size).where(Size.id == product_data.size_id)
            )
            if size is None:
                raise ProductReferenceNotFound(
                    f"Size with id {product_data.size_id} was not found."
                )

        price_changed = (
            "unit_price" in product_data.model_fields_set
            and product_data.unit_price != product.unit_price
        )
        if price_changed:
            effective_time = datetime.now(timezone.utc)
            result = await db.execute(
                select(ProductPriceHistory)
                .where(
                    ProductPriceHistory.product_id == product.id,
                    ProductPriceHistory.effective_until.is_(None),
                )
                .with_for_update()
            )
            current_price = result.scalar_one_or_none()
            if current_price is None:
                raise ProductPriceHistoryNotFound(
                    f"Open price history for product {product.id} was not found."
                )
            current_price.effective_until = effective_time
            db.add(
                ProductPriceHistory(
                    product_id=product.id,
                    price=product_data.unit_price,
                    effective_from=effective_time,
                    effective_until=None,
                )
            )

        for field in product_data.model_fields_set:
            setattr(product, field, getattr(product_data, field))

        await db.flush()
        await db.refresh(product)
        await db.commit()
        return product
    except (
        ProductNotFound,
        ProductReferenceNotFound,
        ProductPriceHistoryNotFound,
    ):
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        if _is_duplicate_course_product_name(exc):
            raise ProductAlreadyExists(
                "A product with this name already exists for the selected course."
            ) from exc
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise


async def deactivate_product(db: AsyncSession, product_id: int) -> None:
    try:
        product = await db.scalar(
            select(Product)
            .where(Product.id == product_id)
            .with_for_update()
        )
        if product is None:
            raise ProductNotFound(f"Product with id {product_id} was not found.")
        if not product.is_active:
            return

        product.is_active = False
        await db.commit()
    except ProductNotFound:
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise