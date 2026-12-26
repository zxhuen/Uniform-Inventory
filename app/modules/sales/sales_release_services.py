from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    FulfillmentStatus,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    SalesOrder,
    SalesOrderItem,
    SalesRelease,
    SalesReleaseItem,
    User,
)
from app.modules.sales.sales_schema import (
    SalesReleaseCreateSchema,
    SalesReleaseItemResponse,
    SalesReleaseResponse,
)


class SalesReleaseOrderNotFoundError(Exception):
    """Raised when the sales order for a release does not exist."""


class SalesReleaseItemNotFoundError(Exception):
    """Raised when a released product is not part of the sales order."""


class SalesReleaseValidationError(Exception):
    """Raised when requested quantities or stock levels are invalid."""


class SalesReleaseConflictError(Exception):
    """Raised when a database constraint prevents release creation."""


def _requested_quantities(
    schema: SalesReleaseCreateSchema,
) -> dict[int, int]:
    return {item.product_id: item.quantity for item in schema.items}


async def _lock_sales_order(
    db: AsyncSession,
    sales_order_id: UUID,
) -> SalesOrder:
    order = await db.scalar(
        select(SalesOrder)
        .where(SalesOrder.id == sales_order_id)
        .with_for_update()
    )
    if order is None:
        raise SalesReleaseOrderNotFoundError(
            f"Sales order with id {sales_order_id} was not found."
        )
    return order


async def _lock_sales_order_items(
    db: AsyncSession,
    sales_order_id: UUID,
) -> list[SalesOrderItem]:
    result = await db.scalars(
        select(SalesOrderItem)
        .where(SalesOrderItem.sales_order_id == sales_order_id)
        .order_by(SalesOrderItem.id)
        .with_for_update()
    )
    return list(result.all())


async def _load_released_totals(
    db: AsyncSession,
    sales_order_id: UUID,
) -> dict[int, int]:
    result = await db.execute(
        select(
            SalesReleaseItem.sales_order_item_id,
            func.sum(SalesReleaseItem.quantity_released),
        )
        .join(
            SalesOrderItem,
            SalesOrderItem.id == SalesReleaseItem.sales_order_item_id,
        )
        .where(SalesOrderItem.sales_order_id == sales_order_id)
        .group_by(SalesReleaseItem.sales_order_item_id)
    )
    return {
        sales_order_item_id: int(released_quantity or 0)
        for sales_order_item_id, released_quantity in result.all()
    }


def _ensure_products_belong_to_order(
    order_items_by_product: dict[int, SalesOrderItem],
    requested_quantities: dict[int, int],
) -> None:
    missing_product_ids = sorted(
        set(requested_quantities) - set(order_items_by_product)
    )
    if missing_product_ids:
        raise SalesReleaseItemNotFoundError(
            "Sales order item(s) not found for product id(s): "
            + ", ".join(str(product_id) for product_id in missing_product_ids)
            + "."
        )


def _validate_remaining_quantities(
    requested_quantities: dict[int, int],
    order_items_by_product: dict[int, SalesOrderItem],
    released_totals: dict[int, int],
) -> list[tuple[SalesOrderItem, int]]:
    selections: list[tuple[SalesOrderItem, int]] = []
    for product_id, quantity in requested_quantities.items():
        order_item = order_items_by_product[product_id]
        already_released = released_totals.get(order_item.id, 0)
        remaining_quantity = order_item.quantity - already_released
        if quantity > remaining_quantity:
            raise SalesReleaseValidationError(
                f"Cannot release {quantity} unit(s) for product {product_id}; "
                f"only {remaining_quantity} remain."
            )
        selections.append((order_item, quantity))
    return selections


async def _lock_inventories(
    db: AsyncSession,
    product_ids: set[int],
) -> dict[int, Inventory]:
    result = await db.scalars(
        select(Inventory)
        .where(Inventory.product_id.in_(product_ids))
        .order_by(Inventory.product_id)
        .with_for_update()
    )
    inventories = {
        inventory.product_id: inventory for inventory in result.all()
    }
    missing_product_ids = sorted(product_ids - set(inventories))
    if missing_product_ids:
        raise SalesReleaseValidationError(
            "Inventory record(s) not found for product id(s): "
            + ", ".join(str(product_id) for product_id in missing_product_ids)
            + "."
        )
    return inventories


def _validate_available_stock(
    selections: list[tuple[SalesOrderItem, int]],
    inventories: dict[int, Inventory],
) -> None:
    for order_item, quantity in selections:
        inventory = inventories[order_item.product_id]
        if inventory.on_hand_quantity < quantity:
            raise SalesReleaseValidationError(
                f"Insufficient stock for product {order_item.product_id}: "
                f"requested {quantity}, available {inventory.on_hand_quantity}."
            )


def _build_release(
    sales_order_id: UUID,
    released_by: UUID,
    notes: str | None,
    selections: list[tuple[SalesOrderItem, int]],
    released_at: datetime,
) -> SalesRelease:
    return SalesRelease(
        sales_order_id=sales_order_id,
        released_by=released_by,
        released_at=released_at,
        notes=notes,
        items=[
            SalesReleaseItem(
                sales_order_item_id=order_item.id,
                quantity_released=quantity,
            )
            for order_item, quantity in selections
        ],
    )


def _apply_inventory_changes(
    db: AsyncSession,
    selections: list[tuple[SalesOrderItem, int]],
    inventories: dict[int, Inventory],
    released_by: UUID,
    notes: str | None,
) -> None:
    for order_item, quantity in selections:
        inventory = inventories[order_item.product_id]
        inventory.on_hand_quantity -= quantity
        if inventory.reserved_quantity > 0:
            inventory.reserved_quantity = max(
                0, inventory.reserved_quantity - quantity
            )
        db.add(
            InventoryMovement(
                product_id=order_item.product_id,
                movement_type=InventoryMovementType.sale,
                quantity=-quantity,
                sales_order_item_id=order_item.id,
                created_by=released_by,
                notes=notes,
            )
        )


def _update_fulfillment_status(
    order: SalesOrder,
    order_items: list[SalesOrderItem],
    released_totals: dict[int, int],
    selections: list[tuple[SalesOrderItem, int]],
    released_at: datetime,
) -> None:
    updated_totals = dict(released_totals)
    for order_item, quantity in selections:
        updated_totals[order_item.id] = (
            updated_totals.get(order_item.id, 0) + quantity
        )

    fully_released = all(
        updated_totals.get(order_item.id, 0) >= order_item.quantity
        for order_item in order_items
    )
    if fully_released:
        order.fulfillment_status = FulfillmentStatus.released
        order.released_at = released_at
    else:
        order.fulfillment_status = FulfillmentStatus.partially_released


def _release_response(
    release: SalesRelease,
    release_items: list[SalesReleaseItem],
    order: SalesOrder,
    product_ids_by_order_item_id: dict[int, int],
) -> SalesReleaseResponse:
    return SalesReleaseResponse(
        id=release.id,
        sales_order_id=release.sales_order_id,
        released_by=release.released_by,
        released_at=release.released_at,
        notes=release.notes,
        created_at=release.created_at,
        fulfillment_status=order.fulfillment_status,
        items=[
            SalesReleaseItemResponse(
                id=item.id,
                sales_order_item_id=item.sales_order_item_id,
                product_id=product_ids_by_order_item_id[
                    item.sales_order_item_id
                ],
                quantity_released=item.quantity_released,
            )
            for item in release_items
        ],
    )

##################################################################################################################
async def create_sales_release(
    db: AsyncSession,
    sales_order_id: UUID,
    schema: SalesReleaseCreateSchema,
    current_user: User,
) -> SalesReleaseResponse:
    requested_quantities = _requested_quantities(schema)

    try:
        order = await _lock_sales_order(db, sales_order_id)
        order_items = await _lock_sales_order_items(db, sales_order_id)
        order_items_by_product = {
            item.product_id: item for item in order_items
        }
        _ensure_products_belong_to_order(
            order_items_by_product,
            requested_quantities,
        )
        released_totals = await _load_released_totals(db, sales_order_id)
        selections = _validate_remaining_quantities(
            requested_quantities,
            order_items_by_product,
            released_totals,
        )
        inventories = await _lock_inventories(
            db,
            set(requested_quantities),
        )
        _validate_available_stock(selections, inventories)

        released_at = datetime.now(timezone.utc)
        release = _build_release(
            sales_order_id=sales_order_id,
            released_by=current_user.id,
            notes=schema.notes,
            selections=selections,
            released_at=released_at,
        )
        db.add(release)
        await db.flush()
        release_items = list(release.items)

        _apply_inventory_changes(
            db=db,
            selections=selections,
            inventories=inventories,
            released_by=current_user.id,
            notes=schema.notes,
        )
        _update_fulfillment_status(
            order=order,
            order_items=order_items,
            released_totals=released_totals,
            selections=selections,
            released_at=released_at,
        )
        await db.flush()

        response = _release_response(
            release=release,
            release_items=release_items,
            order=order,
            product_ids_by_order_item_id={
                item.id: item.product_id for item in order_items
            },
        )
        await db.commit()
        return response
    except IntegrityError as exc:
        await db.rollback()
        raise SalesReleaseConflictError(
            "Conflict while creating sales release."
        ) from exc
    except (
        SalesReleaseOrderNotFoundError,
        SalesReleaseItemNotFoundError,
        SalesReleaseValidationError,
        SalesReleaseConflictError,
    ):
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise
