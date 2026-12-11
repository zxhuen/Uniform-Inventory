import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select

from app.main import app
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
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def stock_order_references(client, create_test_database):
    async def create_references():
        async with create_test_database() as db:
            user = User(
                email=f"stock-orders-{uuid4()}@example.com",
                display_name="Stock Order Test User",
            )
            category = Category(name=f"Stock order category {uuid4()}")
            db.add_all([user, category])
            await db.flush()

            products = [
                Product(
                    category_id=category.id,
                    name=f"Stock order product {index} {uuid4()}",
                    unit_price="10.00",
                )
                for index in range(2)
            ]
            db.add_all(products)
            await db.commit()
            return user, category, [product.id for product in products]

    user, category, product_ids = asyncio.run(create_references())
    app.dependency_overrides[get_current_user] = lambda: user
    yield user, category, product_ids

    async def remove_references():
        async with create_test_database() as db:
            order_ids = select(StockOrder.id).where(
                StockOrder.created_by == user.id
            )
            receipt_ids = select(StockReceipt.id).where(
                StockReceipt.stock_order_id.in_(order_ids)
            )
            receipt_item_ids = select(StockReceiptItem.id).where(
                StockReceiptItem.stock_receipt_id.in_(receipt_ids)
            )
            await db.execute(
                delete(InventoryMovement).where(
                    InventoryMovement.stock_receipt_item_id.in_(receipt_item_ids)
                )
            )
            await db.execute(
                delete(StockReceiptItem).where(
                    StockReceiptItem.stock_receipt_id.in_(receipt_ids)
                )
            )
            await db.execute(
                delete(StockReceipt).where(StockReceipt.stock_order_id.in_(order_ids))
            )
            await db.execute(
                delete(StockOrderItem).where(
                    StockOrderItem.stock_order_id.in_(order_ids)
                )
            )
            await db.execute(
                delete(StockOrder).where(StockOrder.created_by == user.id)
            )
            await db.execute(
                delete(Inventory).where(
                    Inventory.product_id.in_(
                        select(Product.id).where(Product.category_id == category.id)
                    )
                )
            )
            await db.execute(
                delete(Product).where(Product.category_id == category.id)
            )
            await db.execute(delete(Category).where(Category.id == category.id))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_references())


def test_create_stock_order_persists_header_and_items(
    client,
    create_test_database,
    stock_order_references,
):
    user, _, product_ids = stock_order_references

    response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 6,
                    "unit_cost": "12.50",
                },
                {
                    "product_id": product_ids[1],
                    "ordered_quantity": 3,
                    "unit_cost": "8.00",
                },
            ]
        },
    )

    assert response.status_code == 201
    response_data = response.json()
    order_id = UUID(response_data["id"])
    reference_number = UUID(response_data["reference_number"])
    assert response_data["created_by"] == str(user.id)
    assert response_data["status"] == "ordered"
    assert {item["product_id"] for item in response_data["items"]} == set(product_ids)
    assert [item["ordered_quantity"] for item in response_data["items"]] == [6, 3]
    assert [item["unit_cost"] for item in response_data["items"]] == [
        "12.50",
        "8.00",
    ]

    async def verify_records():
        async with create_test_database() as db:
            order = await db.get(StockOrder, order_id)
            items = list(
                (
                    await db.scalars(
                        select(StockOrderItem)
                        .where(StockOrderItem.stock_order_id == order_id)
                        .order_by(StockOrderItem.id)
                    )
                ).all()
            )
            inventory_count = await db.scalar(
                select(Inventory.id).where(
                    Inventory.product_id.in_(product_ids)
                )
            )
            movement_count = await db.scalar(
                select(InventoryMovement.id).where(
                    InventoryMovement.product_id.in_(product_ids)
                )
            )
            assert order is not None
            assert order.reference_number == reference_number
            assert order.created_by == user.id
            assert len(items) == 2
            assert all(item.stock_order_id == order_id for item in items)
            assert inventory_count is None
            assert movement_count is None

    asyncio.run(verify_records())


def test_list_stock_orders_returns_items_with_product_details(
    client,
    stock_order_references,
):
    _, _, product_ids = stock_order_references
    create_response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 4,
                    "unit_cost": "7.25",
                }
            ]
        },
    )
    assert create_response.status_code == 201

    response = client.get("/stock-orders")

    assert response.status_code == 200
    orders = response.json()
    assert len(orders) == 1
    assert orders[0]["id"] == create_response.json()["id"]
    assert len(orders[0]["items"]) == 1
    item = orders[0]["items"][0]
    assert item["product_id"] == product_ids[0]
    assert item["ordered_quantity"] == 4
    assert item["unit_cost"] == "7.25"
    assert item["product"]["id"] == product_ids[0]
    assert item["product"]["name"].startswith("Stock order product 0 ")


def test_receive_stock_order_items_tracks_partial_and_complete_receipts(
    client,
    create_test_database,
    stock_order_references,
):
    user, _, product_ids = stock_order_references
    create_response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 5,
                    "unit_cost": "7.25",
                },
                {
                    "product_id": product_ids[1],
                    "ordered_quantity": 2,
                    "unit_cost": "8.00",
                },
            ]
        },
    )
    assert create_response.status_code == 201
    order_id = UUID(create_response.json()["id"])
    order_item_ids = {
        item["product_id"]: item["id"] for item in create_response.json()["items"]
    }

    async def create_inventory_records():
        async with create_test_database() as db:
            db.add_all([Inventory(product_id=product_id) for product_id in product_ids])
            await db.commit()

    asyncio.run(create_inventory_records())

    first_receipt_payload = {
        "items": [
            {
                "stock_order_item_id": order_item_ids[product_ids[0]],
                "received_quantity": 2,
            }
        ],
        "notes": "First delivery",
    }
    first_response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json=first_receipt_payload,
        headers={"Idempotency-Key": "stock-receipt-first"},
    )
    assert first_response.status_code == 201
    first_receipt = first_response.json()
    assert first_receipt["received_by"] == str(user.id)
    assert first_receipt["notes"] == "First delivery"
    assert first_receipt["items"][0]["received_quantity"] == 2

    replay_response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json=first_receipt_payload,
        headers={"Idempotency-Key": "stock-receipt-first"},
    )
    assert replay_response.status_code == 201
    assert replay_response.json() == first_receipt

    mismatched_replay_response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json={
            "items": [
                {
                    "stock_order_item_id": order_item_ids[product_ids[0]],
                    "received_quantity": 1,
                }
            ],
            "notes": "First delivery",
        },
        headers={"Idempotency-Key": "stock-receipt-first"},
    )
    assert mismatched_replay_response.status_code == 409

    partial_order_response = client.get("/stock-orders")
    assert partial_order_response.status_code == 200
    order_data = partial_order_response.json()[0]
    assert order_data["status"] == "partially_received"
    first_order_item = next(
        item
        for item in order_data["items"]
        if item["id"] == order_item_ids[product_ids[0]]
    )
    assert first_order_item["received_quantity"] == 2
    assert first_order_item["remaining_quantity"] == 3
    assert len(order_data["receipts"]) == 1
    assert len(order_data["receipts"][0]["items"]) == 1

    receipt_details_response = client.get(
        f"/stock-orders/{order_id}/receipts"
    )
    assert receipt_details_response.status_code == 200
    receipt_details = receipt_details_response.json()
    assert len(receipt_details) == 1
    assert receipt_details[0]["id"] == first_receipt["id"]
    assert receipt_details[0]["stock_order_id"] == str(order_id)
    assert receipt_details[0]["notes"] == "First delivery"
    assert receipt_details[0]["items"][0]["received_quantity"] == 2

    second_response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json={
            "items": [
                {
                    "stock_order_item_id": order_item_ids[product_ids[0]],
                    "received_quantity": 3,
                },
                {
                    "stock_order_item_id": order_item_ids[product_ids[1]],
                    "received_quantity": 2,
                },
            ]
        },
        headers={"Idempotency-Key": "stock-receipt-second"},
    )
    assert second_response.status_code == 201

    async def verify_receipt_inventory_and_movement_history():
        async with create_test_database() as db:
            order = await db.get(StockOrder, order_id)
            inventories = list(
                (
                    await db.scalars(
                        select(Inventory)
                        .where(Inventory.product_id.in_(product_ids))
                        .order_by(Inventory.product_id)
                    )
                ).all()
            )
            receipts = list(
                (
                    await db.scalars(
                        select(StockReceipt).where(
                            StockReceipt.stock_order_id == order_id
                        )
                    )
                ).all()
            )
            movements = list(
                (
                    await db.scalars(
                        select(InventoryMovement).where(
                            InventoryMovement.product_id.in_(product_ids)
                        )
                    )
                ).all()
            )
            assert order is not None
            assert order.status.value == "received"
            assert [inventory.on_hand_quantity for inventory in inventories] == [5, 2]
            assert len(receipts) == 2
            assert len(movements) == 3
            assert all(
                movement.movement_type == InventoryMovementType.stock_in
                and movement.stock_receipt_item_id is not None
                for movement in movements
            )

    asyncio.run(verify_receipt_inventory_and_movement_history())

    completed_orders = client.get("/stock-orders").json()
    assert completed_orders[0]["status"] == "received"
    assert len(completed_orders[0]["receipts"]) == 2
    assert all(
        item["remaining_quantity"] == 0
        for item in completed_orders[0]["items"]
    )
    receipt_details = client.get(
        f"/stock-orders/{order_id}/receipts"
    ).json()
    assert len(receipt_details) == 2


def test_get_stock_order_receipts_returns_not_found_for_unknown_order(
    client,
    stock_order_references,
):
    response = client.get(f"/stock-orders/{uuid4()}/receipts")

    assert response.status_code == 404


def test_receive_stock_order_rejects_over_receipt_without_changes(
    client,
    create_test_database,
    stock_order_references,
):
    _, _, product_ids = stock_order_references
    create_response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 2,
                    "unit_cost": "7.25",
                }
            ]
        },
    )
    order_id = UUID(create_response.json()["id"])
    order_item_id = create_response.json()["items"][0]["id"]

    async def create_inventory_record():
        async with create_test_database() as db:
            db.add(Inventory(product_id=product_ids[0]))
            await db.commit()

    asyncio.run(create_inventory_record())

    response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json={
            "items": [
                {
                    "stock_order_item_id": order_item_id,
                    "received_quantity": 3,
                }
            ]
        },
        headers={"Idempotency-Key": "stock-receipt-too-many"},
    )

    assert response.status_code == 422

    async def verify_no_receipt_or_inventory_change():
        async with create_test_database() as db:
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == product_ids[0])
            )
            receipt = await db.scalar(
                select(StockReceipt).where(StockReceipt.stock_order_id == order_id)
            )
            assert inventory is not None
            assert inventory.on_hand_quantity == 0
            assert receipt is None

    asyncio.run(verify_no_receipt_or_inventory_change())


def test_receive_stock_order_rejects_cancelled_order(
    client,
    create_test_database,
    stock_order_references,
):
    _, _, product_ids = stock_order_references
    create_response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 2,
                    "unit_cost": "7.25",
                }
            ]
        },
    )
    order_id = UUID(create_response.json()["id"])
    order_item_id = create_response.json()["items"][0]["id"]

    async def cancel_order_and_create_inventory_record():
        async with create_test_database() as db:
            order = await db.get(StockOrder, order_id)
            assert order is not None
            order.status = StockOrderStatus.cancelled
            db.add(Inventory(product_id=product_ids[0]))
            await db.commit()

    asyncio.run(cancel_order_and_create_inventory_record())

    response = client.post(
        f"/stock-orders/{order_id}/receipts",
        json={
            "items": [
                {
                    "stock_order_item_id": order_item_id,
                    "received_quantity": 1,
                }
            ]
        },
        headers={"Idempotency-Key": "cancelled-stock-receipt"},
    )

    assert response.status_code == 409

    async def verify_cancelled_order_was_not_changed():
        async with create_test_database() as db:
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == product_ids[0])
            )
            receipt = await db.scalar(
                select(StockReceipt).where(StockReceipt.stock_order_id == order_id)
            )
            order = await db.get(StockOrder, order_id)
            assert inventory is not None
            assert inventory.on_hand_quantity == 0
            assert receipt is None
            assert order is not None
            assert order.status.value == "cancelled"

    asyncio.run(verify_cancelled_order_was_not_changed())


def test_delete_stock_order_deactivates_and_hides_order(
    client,
    create_test_database,
    stock_order_references,
):
    _, _, product_ids = stock_order_references
    create_response = client.post(
        "/stock-orders/add-stock-order",
        json={
            "items": [
                {
                    "product_id": product_ids[0],
                    "ordered_quantity": 4,
                    "unit_cost": "7.25",
                }
            ]
        },
    )
    assert create_response.status_code == 201
    order_id = UUID(create_response.json()["id"])

    first_response = client.delete(f"/stock-orders/{order_id}")
    second_response = client.delete(f"/stock-orders/{order_id}")

    assert first_response.status_code == 200
    assert first_response.json() == {
        "detail": "Stock order deactivated successfully."
    }
    assert second_response.status_code == 200
    assert second_response.json() == first_response.json()
    assert client.get("/stock-orders").json() == []

    async def verify_order_history_is_preserved():
        async with create_test_database() as db:
            order = await db.get(StockOrder, order_id)
            items = list(
                (
                    await db.scalars(
                        select(StockOrderItem).where(
                            StockOrderItem.stock_order_id == order_id
                        )
                    )
                ).all()
            )
            assert order is not None
            assert order.is_active is False
            assert order.status.value == "ordered"
            assert len(items) == 1

    asyncio.run(verify_order_history_is_preserved())


def test_delete_stock_order_returns_not_found(client, stock_order_references):
    response = client.delete(f"/stock-orders/{uuid4()}")

    assert response.status_code == 404


def test_list_orderable_products_includes_category_and_filters_inactive_records(
    client,
    create_test_database,
    stock_order_references,
):
    _, category, product_ids = stock_order_references

    async def deactivate_second_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_ids[1])
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_second_product())

    response = client.get("/stock-orders/available-products")

    assert response.status_code == 200
    products = response.json()
    assert len(products) == 1
    assert products[0]["id"] == product_ids[0]
    assert products[0]["category_id"] == category.id
    assert products[0]["category"] == {
        "id": category.id,
        "name": category.name,
        "description": category.description,
    }
    assert products[0]["unit_price"] == "10.00"

    async def deactivate_category():
        async with create_test_database() as db:
            db_category = await db.get(Category, category.id)
            assert db_category is not None
            db_category.is_active = False
            await db.commit()

    asyncio.run(deactivate_category())

    inactive_category_response = client.get("/stock-orders/available-products")
    assert inactive_category_response.status_code == 200
    assert inactive_category_response.json() == []


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"items": []},
        {"items": [{"product_id": 1, "ordered_quantity": 1}]},
        {
            "items": [
                {
                    "product_id": 1,
                    "ordered_quantity": 1,
                    "unit_cost": "1.00",
                    "extra": "not allowed",
                }
            ]
        },
        {
            "items": [
                {
                    "product_id": 1,
                    "ordered_quantity": 1,
                    "unit_cost": "1.00",
                },
                {
                    "product_id": 1,
                    "ordered_quantity": 2,
                    "unit_cost": "2.00",
                },
            ]
        },
    ],
)
def test_create_stock_order_rejects_invalid_payload(
    client,
    stock_order_references,
    payload,
):
    response = client.post("/stock-orders/add-stock-order", json=payload)

    assert response.status_code == 422


def test_create_stock_order_rejects_missing_or_inactive_product(
    client,
    create_test_database,
    stock_order_references,
):
    _, _, product_ids = stock_order_references

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_ids[0])
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    for product_id in (product_ids[0], 999999):
        response = client.post(
            "/stock-orders/add-stock-order",
            json={
                "items": [
                    {
                        "product_id": product_id,
                        "ordered_quantity": 1,
                        "unit_cost": "5.00",
                    }
                ]
            },
        )
        assert response.status_code == 422

    async def verify_no_orders_created():
        async with create_test_database() as db:
            orders = await db.scalars(select(StockOrder))
            assert orders.all() == []

    asyncio.run(verify_no_orders_created())
