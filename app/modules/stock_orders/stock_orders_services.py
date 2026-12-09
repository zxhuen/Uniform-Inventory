from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Product, StockOrder, StockOrderItem, User
from app.modules.stock_orders.stock_orders_schema import (
    StockOrderCreateResponse,
    StockOrderCreateSchema,
    StockOrderItemDetailResponse,
    StockOrderItemResponse,
    StockOrderProductResponse,
    StockOrderReadResponse,
    OrderableProductResponse,
)


class StockOrderProductNotFound(Exception):
    pass


class StockOrderConflict(Exception):
    pass


class StockOrderNotFound(Exception):
    pass


async def list_orderable_products(
    db: AsyncSession,
) -> list[OrderableProductResponse]:
    statement = (
        select(Product, Category)
        .join(Category, Category.id == Product.category_id)
        .where(
            Product.is_active.is_(True),
            Category.is_active.is_(True),
        )
        .order_by(Category.name, Product.name, Product.id)
    )
    result = await db.execute(statement)
    return [
        OrderableProductResponse(
            id=product.id,
            category_id=product.category_id,
            course_id=product.course_id,
            name=product.name,
            description=product.description,
            gender=product.gender,
            size_id=product.size_id,
            unit_price=product.unit_price,
            category=category,
        )
        for product, category in result.all()
    ]


async def list_stock_orders(db: AsyncSession) -> list[StockOrderReadResponse]:
    statement = (
        select(StockOrder, StockOrderItem, Product)
        .join(
            StockOrderItem,
            StockOrderItem.stock_order_id == StockOrder.id,
        )
        .join(Product, Product.id == StockOrderItem.product_id)
        .where(StockOrder.is_active.is_(True))
        .order_by(StockOrder.ordered_at.desc(), StockOrder.id, StockOrderItem.id)
    )
    result = await db.execute(statement)

    orders_by_id: dict[UUID, StockOrderReadResponse] = {}
    for stock_order, item, product in result.all():
        order_response = orders_by_id.get(stock_order.id)
        if order_response is None:
            order_response = StockOrderReadResponse(
                id=stock_order.id,
                reference_number=stock_order.reference_number,
                created_by=stock_order.created_by,
                status=stock_order.status,
                ordered_at=stock_order.ordered_at,
                updated_at=stock_order.updated_at,
                items=[],
            )
            orders_by_id[stock_order.id] = order_response

        order_response.items.append(
            StockOrderItemDetailResponse(
                id=item.id,
                stock_order_id=item.stock_order_id,
                product_id=item.product_id,
                ordered_quantity=item.ordered_quantity,
                unit_cost=item.unit_cost,
                created_at=item.created_at,
                product=StockOrderProductResponse.model_validate(product),
            )
        )

    return list(orders_by_id.values())


async def deactivate_stock_order(db: AsyncSession, stock_order_id: UUID) -> None:
    try:
        result = await db.execute(
            select(StockOrder)
            .where(StockOrder.id == stock_order_id)
            .with_for_update()
        )
        stock_order = result.scalar_one_or_none()
        if stock_order is None:
            raise StockOrderNotFound(
                f"Stock order with id {stock_order_id} was not found."
            )
        if not stock_order.is_active:
            return

        stock_order.is_active = False
        await db.commit()
    except StockOrderNotFound:
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise


def _is_stock_order_unique_conflict(error: IntegrityError) -> bool:
    constraint_name = getattr(
        getattr(error.orig, "diag", None),
        "constraint_name",
        None,
    )
    if constraint_name in {
        "ix_stock_order_items_order_product",
        "stock_orders_reference_number_key",
    }:
        return True

    error_message = str(error.orig)
    return (
        "UNIQUE constraint failed: "
        "stock_order_items.stock_order_id, stock_order_items.product_id"
        in error_message
        or "UNIQUE constraint failed: stock_orders.reference_number"
        in error_message
    )


async def create_stock_order(
    db: AsyncSession,
    stock_order_data: StockOrderCreateSchema,
    created_by: User,
) -> StockOrderCreateResponse:
    try:
        product_ids = [item.product_id for item in stock_order_data.items]
        result = await db.scalars(
            select(Product).where(
                Product.id.in_(product_ids),
                Product.is_active.is_(True),
            )
        )
        active_product_ids = {product.id for product in result.all()}
        missing_product_ids = sorted(set(product_ids) - active_product_ids)
        if missing_product_ids:
            raise StockOrderProductNotFound(
                "Active products not found for id(s): "
                + ", ".join(str(product_id) for product_id in missing_product_ids)
                + "."
            )

        stock_order = StockOrder(created_by=created_by.id)
        stock_order.items = [
            StockOrderItem(
                product_id=item.product_id,
                ordered_quantity=item.ordered_quantity,
                unit_cost=item.unit_cost,
            )
            for item in stock_order_data.items
        ]
        db.add(stock_order)
        await db.flush()
        await db.refresh(stock_order)

        items_result = await db.scalars(
            select(StockOrderItem)
            .where(StockOrderItem.stock_order_id == stock_order.id)
            .order_by(StockOrderItem.id)
        )
        item_responses = [
            StockOrderItemResponse.model_validate(item)
            for item in items_result.all()
        ]

        response = StockOrderCreateResponse(
            id=stock_order.id,
            reference_number=stock_order.reference_number,
            created_by=stock_order.created_by,
            status=stock_order.status,
            ordered_at=stock_order.ordered_at,
            updated_at=stock_order.updated_at,
            items=item_responses,
        )
        await db.commit()
        return response
    except StockOrderProductNotFound:
        await db.rollback()
        raise
    except IntegrityError as exc:
        await db.rollback()
        if _is_stock_order_unique_conflict(exc):
            raise StockOrderConflict(
                "A stock order with conflicting unique values already exists."
            ) from exc
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise
