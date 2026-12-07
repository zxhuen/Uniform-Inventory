import asyncio
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app.main import app
from app.models import (
    Category,
    Course,
    Inventory,
    InventoryMovement,
    Product,
    ProductPriceHistory,
    Size,
    User,
)
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def product_references(client, create_test_database, cleanup):
    async def create_references():
        async with create_test_database() as db:
            user = User(
                email=f"products-{uuid4()}@example.com",
                display_name="Product Test User",
            )
            category = Category(
                name=f"Product test category {uuid4()}",
                description="Used by product endpoint tests.",
            )
            course = Course(code=f"PT-{uuid4().hex[:12]}", name="Product Test Course")
            size = Size(name=f"S{uuid4().hex[:8]}")
            db.add_all([user, category, course, size])
            await db.commit()
            return user, category, course, size

    user, category, course, size = asyncio.run(create_references())
    app.dependency_overrides[get_current_user] = lambda: user
    yield user, category, course, size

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
            await db.execute(
                delete(Product).where(Product.category_id == category.id)
            )
            await db.execute(delete(Category).where(Category.id == category.id))
            await db.execute(delete(Course).where(Course.id == course.id))
            await db.execute(delete(Size).where(Size.id == size.id))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_references())


def test_create_product_initializes_related_records(
    client,
    create_test_database,
    product_references,
):
    user, category, course, size = product_references

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "course_id": course.id,
            "name": "Product API Test Uniform",
            "description": "A product created by the API test.",
            "gender": "Unisex",
            "size_id": size.id,
            "unit_price": "25.00",
        },
    )

    assert response.status_code == 201
    product_data = response.json()
    assert product_data["category_id"] == category.id
    assert product_data["course_id"] == course.id
    assert product_data["size_id"] == size.id
    assert product_data["name"] == "Product API Test Uniform"
    assert product_data["unit_price"] == "25.00"
    assert product_data["is_active"] is True
    assert "sku" not in product_data
    assert "color" not in product_data
    assert "image_url" not in product_data

    async def verify_related_records():
        async with create_test_database() as db:
            product_id = product_data["id"]
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == product_id)
            )
            price_history = await db.scalar(
                select(ProductPriceHistory).where(
                    ProductPriceHistory.product_id == product_id
                )
            )
            movement = await db.scalar(
                select(InventoryMovement).where(
                    InventoryMovement.product_id == product_id
                )
            )
            assert inventory is not None
            assert inventory.on_hand_quantity == 0
            assert inventory.reserved_quantity == 0
            assert inventory.reorder_level == 0
            assert price_history is not None
            assert price_history.price == Decimal("25.00")
            assert price_history.effective_from is not None
            assert price_history.effective_until is None
            assert movement is not None
            assert movement.quantity == 0
            assert movement.movement_type.value == "adjustment"
            assert movement.created_by == user.id

    asyncio.run(verify_related_records())


def test_list_products_returns_active_products(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Listed Product",
            "unit_price": "10.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    response = client.get("/products")

    assert response.status_code == 200
    listed_product = next(
        item for item in response.json() if item["id"] == product_id
    )
    assert listed_product["name"] == "Listed Product"
    assert listed_product["is_active"] is True

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    response_after_deactivation = client.get("/products")

    assert response_after_deactivation.status_code == 200
    assert all(
        item["id"] != product_id for item in response_after_deactivation.json()
    )


def test_create_product_rejects_inactive_category(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references

    async def deactivate_category():
        async with create_test_database() as db:
            db_category = await db.get(Category, category.id)
            assert db_category is not None
            db_category.is_active = False
            await db.commit()

    asyncio.run(deactivate_category())

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Invalid product category",
            "unit_price": "12.00",
        },
    )

    assert response.status_code == 422
    assert "active category" in response.json()["detail"].casefold()


def test_create_product_rejects_inactive_size(
    client,
    create_test_database,
    product_references,
):
    _, category, _, size = product_references

    async def deactivate_size():
        async with create_test_database() as db:
            db_size = await db.get(Size, size.id)
            assert db_size is not None
            db_size.is_active = False
            await db.commit()

    asyncio.run(deactivate_size())

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "size_id": size.id,
            "name": "Product with inactive size",
            "unit_price": "12.00",
        },
    )

    assert response.status_code == 422
    assert "active size" in response.json()["detail"].casefold()


@pytest.mark.parametrize(
    "optional_reference",
    [
        {"course_id": 999999},
        {"size_id": 999999},
    ],
)
def test_create_product_rejects_invalid_optional_references(
    client,
    product_references,
    optional_reference,
):
    _, category, _, _ = product_references

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Invalid optional reference",
            "unit_price": "12.00",
            **optional_reference,
        },
    )

    assert response.status_code == 422


def test_create_product_rejects_invalid_payload(client, product_references):
    _, category, _, _ = product_references

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "   ",
            "unit_price": "12.999",
        },
    )

    assert response.status_code == 422
