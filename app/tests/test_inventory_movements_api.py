import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.main import app
from app.models import (
    Category,
    Inventory,
    InventoryMovement,
    Product,
    ProductPriceHistory,
    User,
)
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def inventory_movement_products(client, create_test_database, cleanup):
    async def create_references():
        async with create_test_database() as db:
            user = User(
                email=f"movement-{uuid4()}@example.com",
                display_name="Movement Test User",
            )
            category_one = Category(name=f"Movement category one {uuid4()}")
            category_two = Category(name=f"Movement category two {uuid4()}")
            db.add_all([user, category_one, category_two])
            await db.commit()
            return user, category_one, category_two

    user, category_one, category_two = asyncio.run(create_references())
    app.dependency_overrides[get_current_user] = lambda: user

    first_product_response = client.post(
        "/products/add-product",
        json={
            "category_id": category_one.id,
            "name": "First movement product",
            "gender": "Unisex",
            "unit_price": "10.00",
        },
    )
    second_product_response = client.post(
        "/products/add-product",
        json={
            "category_id": category_two.id,
            "name": "Second movement product",
            "unit_price": "12.00",
        },
    )
    assert first_product_response.status_code == 201
    assert second_product_response.status_code == 201
    first_product_id = first_product_response.json()["id"]
    second_product_id = second_product_response.json()["id"]

    first_stock_response = client.post(
        "/inventory/add-stock",
        json={"product_id": first_product_id, "quantity": 5},
    )
    second_stock_response = client.post(
        "/inventory/add-stock",
        json={"product_id": second_product_id, "quantity": 8},
    )
    assert first_stock_response.status_code == 200
    assert second_stock_response.status_code == 200

    yield user, category_one, category_two, first_product_id, second_product_id

    async def remove_references():
        async with create_test_database() as db:
            product_ids = select(Product.id).where(
                Product.category_id.in_([category_one.id, category_two.id])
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
            await db.execute(delete(Product).where(Product.id.in_(product_ids)))
            await db.execute(
                delete(Category).where(
                    Category.id.in_([category_one.id, category_two.id])
                )
            )
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_references())


def test_list_inventory_movements_filters_by_category_product_and_type(
    client,
    inventory_movement_products,
):
    _, category_one, _, first_product_id, second_product_id = (
        inventory_movement_products
    )

    response = client.get(
        "/inventory-movements",
        params={
            "category_id": category_one.id,
            "product_id": first_product_id,
            "movement_type": "stock_in",
        },
    )

    assert response.status_code == 200
    movements = response.json()
    assert len(movements) == 1
    movement = movements[0]
    assert movement["product_id"] == first_product_id
    assert movement["movement_type"] == "stock_in"
    assert movement["quantity"] == 5
    assert movement["product"]["category_id"] == category_one.id
    assert movement["product"]["course_id"] is None
    assert movement["product"]["name"] == "First movement product"
    assert movement["product"]["gender"] == "Unisex"
    assert movement["product"]["description"] is None
    assert movement["product"]["size_id"] is None
    assert movement["product"]["unit_price"] == "10.00"
    assert movement["product"]["is_active"] is True
    assert "created_at" in movement["product"]
    assert "updated_at" in movement["product"]

    other_product_response = client.get(
        "/inventory-movements",
        params={"product_id": second_product_id},
    )
    assert other_product_response.status_code == 200
    assert all(
        item["product_id"] == second_product_id
        for item in other_product_response.json()
    )


def test_list_inventory_movements_includes_inactive_product_history(
    client,
    create_test_database,
    inventory_movement_products,
):
    _, _, _, first_product_id, _ = inventory_movement_products

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, first_product_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    response = client.get(
        "/inventory-movements",
        params={
            "product_id": first_product_id,
            "movement_type": "stock_in",
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


@pytest.mark.parametrize(
    "params",
    [
        {"product_id": 0},
        {"category_id": -1},
        {"movement_type": "invalid"},
    ],
)
def test_list_inventory_movements_rejects_invalid_filters(
    client,
    inventory_movement_products,
    params,
):
    response = client.get("/inventory-movements", params=params)

    assert response.status_code == 422
