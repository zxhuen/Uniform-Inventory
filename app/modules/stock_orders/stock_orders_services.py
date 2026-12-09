from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Category,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    Product,
    StockOrder,
    StockOrderItem,
    StockOrderStatus,
    StockReceipt,
    StockReceiptItem,
    User,
)
from app.modules.stock_orders.stock_orders_schema import (
    StockOrderCreateResponse,
    StockOrderCreateSchema,
    StockOrderItemDetailResponse,
    StockOrderItemResponse,
    StockOrderProductResponse,
    StockOrderReceiveSchema,
    StockOrderReadResponse,
    OrderableProductResponse,
    StockReceiptItemResponse,
    StockReceiptResponse,
)
class StockOrderProductNotFound(Exception):
    pass


class StockOrderConflict(Exception):
    pass


class StockOrderNotFound(Exception):
    pass


class StockOrderItemNotFound(Exception):
    pass


class StockOrderReceiveValidationError(Exception):
    pass


class StockOrderInventoryRecordNotFound(Exception):
    pass


def _is_receipt_idempotency_conflict(error: IntegrityError) -> bool:
    constraint_name = getattr(
        getattr(error.orig, "diag", None),
        "constraint_name",
        None,
    )
    if constraint_name == "uq_stock_receipts_idempotency_key":
        return True
    return (
        "UNIQUE constraint failed: stock_receipts.idempotency_key"
        in str(error.orig)
    )


def _stock_receipt_response(
    receipt: StockReceipt,
    receipt_items: list[StockReceiptItem],
) -> StockReceiptResponse:
    return StockReceiptResponse(
        id=receipt.id,
        stock_order_id=receipt.stock_order_id,
        reference_number=receipt.reference_number,
        received_by=receipt.received_by,
        received_at=receipt.received_at,
        notes=receipt.notes,
        created_at=receipt.created_at,
        items=[
            StockReceiptItemResponse.model_validate(item) for item in receipt_items
        ],
    )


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
    items = result.all()
    if not items:
        return []

    order_ids = {stock_order.id for stock_order, _, _ in items}
    received_totals_result = await db.execute(
        select(
            StockReceiptItem.stock_order_item_id,
            func.sum(StockReceiptItem.received_quantity),
        )
        .join(
            StockOrderItem,
            StockOrderItem.id == StockReceiptItem.stock_order_item_id,
        )
        .where(StockOrderItem.stock_order_id.in_(order_ids))
        .group_by(StockReceiptItem.stock_order_item_id)
    )
    received_totals = dict(received_totals_result.all())

    for stock_order, item, product in items:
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
                receipts=[],
            )
            orders_by_id[stock_order.id] = order_response

        received_quantity = received_totals.get(item.id, 0)
        order_response.items.append(
            StockOrderItemDetailResponse(
                id=item.id,
                stock_order_id=item.stock_order_id,
                product_id=item.product_id,
                ordered_quantity=item.ordered_quantity,
                unit_cost=item.unit_cost,
                created_at=item.created_at,
                received_quantity=received_quantity,
                remaining_quantity=item.ordered_quantity - received_quantity,
                product=StockOrderProductResponse.model_validate(product),
            )
        )

    receipt_rows_result = await db.execute(
        select(StockReceipt, StockReceiptItem)
        .join(
            StockReceiptItem,
            StockReceiptItem.stock_receipt_id == StockReceipt.id,
        )
        .where(StockReceipt.stock_order_id.in_(order_ids))
        .order_by(
            StockReceipt.received_at,
            StockReceipt.id,
            StockReceiptItem.id,
        )
    )
    receipts_by_id: dict[UUID, StockReceiptResponse] = {}
    for receipt, receipt_item in receipt_rows_result.all():
        receipt_response = receipts_by_id.get(receipt.id)
        if receipt_response is None:
            receipt_response = StockReceiptResponse(
                id=receipt.id,
                stock_order_id=receipt.stock_order_id,
                reference_number=receipt.reference_number,
                received_by=receipt.received_by,
                received_at=receipt.received_at,
                notes=receipt.notes,
                created_at=receipt.created_at,
                items=[],
            )
            receipts_by_id[receipt.id] = receipt_response
            orders_by_id[receipt.stock_order_id].receipts.append(receipt_response)

        receipt_response.items.append(
            StockReceiptItemResponse.model_validate(receipt_item)
        )

    return list(orders_by_id.values())


async def receive_stock_order_items(
    db: AsyncSession,
    stock_order_id: UUID,
    receive_data: StockOrderReceiveSchema,
    received_by: User,
    idempotency_key: str,
) -> StockReceiptResponse:
    idempotency_key = idempotency_key.strip()
    if not idempotency_key:
        raise StockOrderReceiveValidationError(
            "The Idempotency-Key header must not be blank."
        )

    requested_quantities = {
        item.stock_order_item_id: item.received_quantity
        for item in receive_data.items
    }

    try:
        stock_order = await db.scalar(
            select(StockOrder)
            .where(StockOrder.id == stock_order_id)
            .with_for_update()
        )
        if stock_order is None:
            raise StockOrderNotFound(
                f"Stock order with id {stock_order_id} was not found."
            )

        existing_receipt = await db.scalar(
            select(StockReceipt).where(
                StockReceipt.idempotency_key == idempotency_key
            )
        )
        if existing_receipt is not None:
            existing_items_result = await db.scalars(
                select(StockReceiptItem)
                .where(StockReceiptItem.stock_receipt_id == existing_receipt.id)
                .order_by(StockReceiptItem.stock_order_item_id)
            )
            existing_items = list(existing_items_result.all())
            existing_quantities = {
                item.stock_order_item_id: item.received_quantity
                for item in existing_items
            }
            if (
                existing_receipt.stock_order_id != stock_order_id
                or existing_receipt.received_by != received_by.id
                or existing_receipt.notes != receive_data.notes
                or existing_quantities != requested_quantities
            ):
                raise StockOrderConflict(
                    "The Idempotency-Key was already used for a different receipt."
                )
            response = _stock_receipt_response(existing_receipt, existing_items)
            await db.rollback()
            return response

        if stock_order.status == StockOrderStatus.cancelled:
            raise StockOrderConflict("Cancelled stock orders cannot receive items.")

        order_items_result = await db.scalars(
            select(StockOrderItem)
            .where(StockOrderItem.stock_order_id == stock_order_id)
            .order_by(StockOrderItem.id)
            .with_for_update()
        )
        order_items = list(order_items_result.all())
        order_items_by_id = {item.id: item for item in order_items}
        missing_item_ids = sorted(set(requested_quantities) - set(order_items_by_id))
        if missing_item_ids:
            raise StockOrderItemNotFound(
                "Stock order item(s) not found for this order: "
                + ", ".join(str(item_id) for item_id in missing_item_ids)
                + "."
            )

        previous_totals_result = await db.execute(
            select(
                StockReceiptItem.stock_order_item_id,
                func.sum(StockReceiptItem.received_quantity),
            )
            .where(
                StockReceiptItem.stock_order_item_id.in_(requested_quantities)
            )
            .group_by(StockReceiptItem.stock_order_item_id)
        )
        previous_totals = dict(previous_totals_result.all())
        for item_id, received_quantity in requested_quantities.items():
            order_item = order_items_by_id[item_id]
            remaining_quantity = (
                order_item.ordered_quantity - previous_totals.get(item_id, 0)
            )
            if received_quantity > remaining_quantity:
                raise StockOrderReceiveValidationError(
                    f"Cannot receive {received_quantity} units for stock order "
                    f"item {item_id}; only {remaining_quantity} remain."
                )

        product_ids = sorted(
            {order_items_by_id[item_id].product_id for item_id in requested_quantities}
        )
        inventories_result = await db.scalars(
            select(Inventory)
            .where(Inventory.product_id.in_(product_ids))
            .order_by(Inventory.product_id)
            .with_for_update()
        )
        inventories_by_product = {
            inventory.product_id: inventory for inventory in inventories_result.all()
        }
        missing_product_ids = sorted(set(product_ids) - set(inventories_by_product))
        if missing_product_ids:
            raise StockOrderInventoryRecordNotFound(
                "Inventory record missing for product id(s): "
                + ", ".join(str(product_id) for product_id in missing_product_ids)
                + "."
            )

        receipt = StockReceipt(
            stock_order_id=stock_order_id,
            received_by=received_by.id,
            notes=receive_data.notes,
            idempotency_key=idempotency_key,
            items=[
                StockReceiptItem(
                    stock_order_item_id=item_id,
                    received_quantity=quantity,
                )
                for item_id, quantity in requested_quantities.items()
            ],
        )
        db.add(receipt)
        await db.flush()

        for receipt_item in receipt.items:
            order_item = order_items_by_id[receipt_item.stock_order_item_id]
            inventory = inventories_by_product[order_item.product_id]
            inventory.on_hand_quantity += receipt_item.received_quantity
            db.add(
                InventoryMovement(
                    product_id=order_item.product_id,
                    movement_type=InventoryMovementType.stock_in,
                    quantity=receipt_item.received_quantity,
                    stock_receipt_item_id=receipt_item.id,
                    created_by=received_by.id,
                    notes=receive_data.notes,
                )
            )

        all_totals_result = await db.execute(
            select(
                StockReceiptItem.stock_order_item_id,
                func.sum(StockReceiptItem.received_quantity),
            )
            .join(
                StockOrderItem,
                StockOrderItem.id == StockReceiptItem.stock_order_item_id,
            )
            .where(StockOrderItem.stock_order_id == stock_order_id)
            .group_by(StockReceiptItem.stock_order_item_id)
        )
        all_totals = dict(all_totals_result.all())
        fully_received = all(
            all_totals.get(item.id, 0) >= item.ordered_quantity
            for item in order_items
        )
        stock_order.status = (
            StockOrderStatus.received
            if fully_received
            else StockOrderStatus.partially_received
        )

        await db.flush()
        await db.refresh(receipt)
        receipt_items_result = await db.scalars(
            select(StockReceiptItem)
            .where(StockReceiptItem.stock_receipt_id == receipt.id)
            .order_by(StockReceiptItem.id)
        )
        response = _stock_receipt_response(
            receipt,
            list(receipt_items_result.all()),
        )
        await db.commit()
        return response
    except IntegrityError as exc:
        await db.rollback()
        if not _is_receipt_idempotency_conflict(exc):
            raise

        existing_receipt = await db.scalar(
            select(StockReceipt).where(
                StockReceipt.idempotency_key == idempotency_key
            )
        )
        if existing_receipt is None:
            raise

        existing_items_result = await db.scalars(
            select(StockReceiptItem)
            .where(StockReceiptItem.stock_receipt_id == existing_receipt.id)
            .order_by(StockReceiptItem.stock_order_item_id)
        )
        existing_items = list(existing_items_result.all())
        existing_quantities = {
            item.stock_order_item_id: item.received_quantity
            for item in existing_items
        }
        if (
            existing_receipt.stock_order_id != stock_order_id
            or existing_receipt.received_by != received_by.id
            or existing_receipt.notes != receive_data.notes
            or existing_quantities != requested_quantities
        ):
            raise StockOrderConflict(
                "The Idempotency-Key was already used for a different receipt."
            ) from exc
        response = _stock_receipt_response(existing_receipt, existing_items)
        await db.rollback()
        return response
    except (
        StockOrderNotFound,
        StockOrderConflict,
        StockOrderItemNotFound,
        StockOrderReceiveValidationError,
        StockOrderInventoryRecordNotFound,
    ):
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise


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
