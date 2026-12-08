import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.main import app
from app.models import (
    Category,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    Product,
    ProductPriceHistory,
    User,
)
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def stock_product(client, create_test_database, cleanup):
    async def create_references():
        async with create_test_database() as db:
            user = User(
                email=f"inventory-{uuid4()}@example.com",
                display_name="Inventory Test User",
            )
            category = Category(name=f"Inventory test category {uuid4()}")
            db.add_all([user, category])
            await db.commit()
            return user, category

    user, category = asyncio.run(create_references())
    app.dependency_overrides[get_current_user] = lambda: user
    product_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Inventory API test product",
            "unit_price": "10.00",
        },
    )
    assert product_response.status_code == 201
    product_id = product_response.json()["id"]

    yield user, category, product_id

    async def remove_references():
        async with create_test_database() as db:
            product_ids = select(Product.id).where(
                Product.category_id == category.id
            )
            await db.execute(
                delete(InventoryMovement).where(
                    InventoryMovement.product_id.in_(product_ids)
                )
            )
            await db.execute(
                delete(ProductPriceHistory).where(
                    ProductPriceHistory.product_id.in_(product_ids)
                )
            )
            await db.execute(
                delete(Inventory).where(Inventory.product_id.in_(product_ids))
            )
            await db.execute(delete(Product).where(Product.category_id == category.id))
            await db.execute(delete(Category).where(Category.id == category.id))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_references())


def test_add_stock_updates_inventory_and_records_movement(
    client,
    create_test_database,
    stock_product,
):
    user, _, product_id = stock_product

    response = client.post(
        "/inventory/add-stock",
        json={
            "product_id": product_id,
            "quantity": 12,
            "notes": "Initial stock received",
        },
    )

    assert response.status_code == 200
    assert response.json()["product_id"] == product_id
    assert response.json()["on_hand_quantity"] == 12

    async def verify_records():
        async with create_test_database() as db:
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == product_id)
            )
            movement = await db.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.product_id == product_id,
                    InventoryMovement.movement_type
                    == InventoryMovementType.stock_in,
                )
            )
            assert inventory is not None
            assert inventory.on_hand_quantity == 12
            assert movement is not None
            assert movement.quantity == 12
            assert movement.created_by == user.id
            assert movement.notes == "Initial stock received"
            assert movement.stock_receipt_item_id is None

    asyncio.run(verify_records())


def test_list_inventory_can_filter_by_category(
    client,
    stock_product,
):
    _, category, product_id = stock_product

    all_response = client.get("/inventory")
    filtered_response = client.get(
        "/inventory",
        params={"category_id": category.id},
    )
    empty_response = client.get(
        "/inventory",
        params={"category_id": 999999},
    )
    invalid_response = client.get(
        "/inventory",
        params={"category_id": 0},
    )

    assert all_response.status_code == 200
    assert filtered_response.status_code == 200
    filtered_items = filtered_response.json()
    assert any(item["product"]["id"] == product_id for item in filtered_items)
    assert all(
        item["product"]["category_id"] == category.id for item in filtered_items
    )
    matching_product = next(
        item["product"]
        for item in filtered_items
        if item["product"]["id"] == product_id
    )
    assert matching_product["name"] == "Inventory API test product"
    assert empty_response.status_code == 200
    assert empty_response.json() == []
    assert invalid_response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"product_id": 1, "quantity": 0},
        {"product_id": 1, "quantity": -1},
        {"product_id": 1, "quantity": True},
        {"product_id": 1, "quantity": 1.5},
        {"product_id": 1, "quantity": 1, "unexpected": "field"},
    ],
)
def test_add_stock_rejects_invalid_payload(client, stock_product, payload):
    response = client.post("/inventory/add-stock", json=payload)

    assert response.status_code == 422


def test_add_stock_returns_not_found_for_missing_or_inactive_product(
    client,
    create_test_database,
    stock_product,
):
    _, _, product_id = stock_product

    missing_response = client.post(
        "/inventory/add-stock",
        json={"product_id": 999999, "quantity": 2},
    )
    assert missing_response.status_code == 404

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    inactive_response = client.post(
        "/inventory/add-stock",
        json={"product_id": product_id, "quantity": 2},
    )
    assert inactive_response.status_code == 404


def test_add_stock_fails_without_inventory_record_and_does_not_create_movement(
    client,
    create_test_database,
    stock_product,
):
    _, _, product_id = stock_product

    async def delete_inventory():
        async with create_test_database() as db:
            await db.execute(
                delete(Inventory).where(Inventory.product_id == product_id)
            )
            await db.commit()

    asyncio.run(delete_inventory())

    response = client.post(
        "/inventory/add-stock",
        json={"product_id": product_id, "quantity": 2},
    )

    assert response.status_code == 500

    async def verify_movement_was_not_created():
        async with create_test_database() as db:
            movement = await db.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.product_id == product_id,
                    InventoryMovement.movement_type
                    == InventoryMovementType.stock_in,
                )
            )
            assert movement is None

    asyncio.run(verify_movement_was_not_created())
