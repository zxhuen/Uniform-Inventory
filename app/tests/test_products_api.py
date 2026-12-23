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
            "gender": "M",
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


def test_create_product_rejects_duplicate_name_within_course(
    client,
    product_references,
):
    _, category, course, _ = product_references
    product_data = {
        "category_id": category.id,
        "course_id": course.id,
        "name": "Duplicate course product",
        "unit_price": "25.00",
    }

    first_response = client.post("/products/add-product", json=product_data)
    duplicate_response = client.post("/products/add-product", json=product_data)

    assert first_response.status_code == 201
    assert duplicate_response.status_code == 409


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


def test_product_form_options_returns_active_reference_records(
    client,
    create_test_database,
    product_references,
):
    _, category, course, size = product_references
    response = client.get("/products/form-options")

    assert response.status_code == 200
    options = response.json()
    category_ids = {item["id"] for item in options["categories"]}
    course_ids = {item["id"] for item in options["courses"]}
    size_ids = {item["id"] for item in options["sizes"]}
    assert category.id in category_ids
    assert course.id in course_ids
    assert size.id in size_ids
    assert all(item["is_active"] for item in options["courses"])
    assert all(item["is_active"] for item in options["sizes"])

    async def deactivate_references():
        async with create_test_database() as db:
            db_category = await db.get(Category, category.id)
            db_course = await db.get(Course, course.id)
            db_size = await db.get(Size, size.id)
            assert db_category is not None
            assert db_course is not None
            assert db_size is not None
            db_category.is_active = False
            db_course.is_active = False
            db_size.is_active = False
            await db.commit()

    asyncio.run(deactivate_references())

    response_with_inactive_references = client.get("/products/form-options")

    assert response_with_inactive_references.status_code == 200
    inactive_options = response_with_inactive_references.json()
    assert category.id not in {item["id"] for item in inactive_options["categories"]}
    assert course.id not in {item["id"] for item in inactive_options["courses"]}
    assert size.id not in {item["id"] for item in inactive_options["sizes"]}


def test_list_all_products_includes_active_and_inactive_products(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    active_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Active listed product",
            "unit_price": "10.00",
        },
    )
    inactive_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Inactive listed product",
            "unit_price": "12.00",
        },
    )
    assert active_response.status_code == 201
    assert inactive_response.status_code == 201
    active_id = active_response.json()["id"]
    inactive_id = inactive_response.json()["id"]

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, inactive_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    response = client.get("/products/list-all")

    assert response.status_code == 200
    products_by_id = {product["id"]: product for product in response.json()}
    assert products_by_id[active_id]["is_active"] is True
    assert products_by_id[inactive_id]["is_active"] is False


def test_delete_product_soft_deletes_and_hides_product(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product to soft delete",
            "unit_price": "10.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    response = client.delete(f"/products/delete-product/{product_id}")

    assert response.status_code == 200
    assert response.json() == {"detail": "Product deactivated successfully."}
    assert all(
        item["id"] != product_id for item in client.get("/products").json()
    )

    all_products_response = client.get("/products/list-all")
    assert all_products_response.status_code == 200
    deleted_product = next(
        item for item in all_products_response.json() if item["id"] == product_id
    )
    assert deleted_product["is_active"] is False

    async def verify_product_is_still_stored():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            assert product.is_active is False

    asyncio.run(verify_product_is_still_stored())


def test_delete_inactive_product_is_idempotent(
    client,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product deactivated twice",
            "unit_price": "10.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    first_response = client.delete(f"/products/delete-product/{product_id}")
    second_response = client.delete(f"/products/delete-product/{product_id}")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json() == first_response.json()


def test_delete_missing_product_returns_not_found(client, product_references):
    response = client.delete("/products/delete-product/999999")

    assert response.status_code == 404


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


@pytest.mark.parametrize("gender", ["M", "F", None])
def test_create_product_accepts_only_capital_m_or_f_gender(
    client,
    product_references,
    gender,
):
    _, category, _, _ = product_references

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": f"Gender {gender} product",
            "gender": gender,
            "unit_price": "12.00",
        },
    )

    assert response.status_code == 201
    assert response.json()["gender"] == gender


@pytest.mark.parametrize(
    "gender",
    ["m", "f", "Male", "Female", "Unisex", "MM"],
)
def test_create_product_rejects_invalid_gender(
    client,
    product_references,
    gender,
):
    _, category, _, _ = product_references

    response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": f"Invalid gender {gender} product",
            "gender": gender,
            "unit_price": "12.00",
        },
    )

    assert response.status_code == 422
    assert "gender" in response.json()["detail"].casefold()


def test_edit_product_updates_fields_and_price_history(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Original product name",
            "unit_price": "25.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    response = client.put(
        f"/products/edit-product/{product_id}",
        json={
            "name": "Updated uniform shirt",
            "description": None,
            "unit_price": "27.50",
        },
    )

    assert response.status_code == 200
    product_data = response.json()
    assert product_data["name"] == "Updated uniform shirt"
    assert product_data["description"] is None
    assert product_data["unit_price"] == "27.50"

    async def verify_price_history():
        async with create_test_database() as db:
            history = list(
                (
                    await db.scalars(
                        select(ProductPriceHistory)
                        .where(ProductPriceHistory.product_id == product_id)
                        .order_by(ProductPriceHistory.effective_from)
                    )
                ).all()
            )
            assert len(history) == 2
            assert history[0].price == Decimal("25.00")
            assert history[0].effective_until is not None
            assert history[1].price == Decimal("27.50")
            assert history[1].effective_until is None
            assert (
                history[0].effective_until == history[1].effective_from
            )

    asyncio.run(verify_price_history())


def test_list_product_price_history_returns_prices_in_chronological_order(
    client,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product with price history",
            "unit_price": "25.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    update_response = client.put(
        f"/products/edit-product/{product_id}",
        json={"unit_price": "27.50"},
    )
    assert update_response.status_code == 200

    response = client.get(f"/products/{product_id}/price-history")

    assert response.status_code == 200
    price_history = response.json()
    assert len(price_history) == 2
    assert [item["price"] for item in price_history] == ["25.00", "27.50"]
    assert price_history[0]["product_id"] == product_id
    assert price_history[0]["effective_until"] is not None
    assert price_history[1]["effective_until"] is None
    assert (
        price_history[0]["effective_until"]
        == price_history[1]["effective_from"]
    )


def test_list_product_price_history_returns_empty_list_when_product_has_no_history(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product with cleared price history",
            "unit_price": "25.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    async def remove_history():
        async with create_test_database() as db:
            await db.execute(
                delete(ProductPriceHistory).where(
                    ProductPriceHistory.product_id == product_id
                )
            )
            await db.commit()

    asyncio.run(remove_history())

    response = client.get(f"/products/{product_id}/price-history")

    assert response.status_code == 200
    assert response.json() == []


def test_list_product_price_history_is_available_for_inactive_product(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Inactive product price history",
            "unit_price": "25.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    response = client.get(f"/products/{product_id}/price-history")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["price"] == "25.00"


@pytest.mark.parametrize("product_id", [0, -1])
def test_list_product_price_history_rejects_non_positive_product_id(
    client,
    product_references,
    product_id,
):
    response = client.get(f"/products/{product_id}/price-history")

    assert response.status_code == 422


def test_list_product_price_history_returns_not_found_for_missing_product(
    client,
    product_references,
):
    response = client.get("/products/999999/price-history")

    assert response.status_code == 404


def test_edit_product_rejects_duplicate_name_within_course(
    client,
    product_references,
):
    _, category, course, _ = product_references
    first_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "course_id": course.id,
            "name": "Existing course product",
            "unit_price": "25.00",
        },
    )
    second_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "course_id": course.id,
            "name": "Another course product",
            "unit_price": "25.00",
        },
    )
    assert first_response.status_code == 201
    assert second_response.status_code == 201

    response = client.put(
        f"/products/edit-product/{second_response.json()['id']}",
        json={"name": "Existing course product"},
    )

    assert response.status_code == 409


def test_edit_product_without_price_change_keeps_history_unchanged(
    client,
    create_test_database,
    product_references,
):
    _, category, course, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "course_id": course.id,
            "name": "Product with course",
            "unit_price": "15.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    response = client.put(
        f"/products/edit-product/{product_id}",
        json={"course_id": None},
    )

    assert response.status_code == 200
    assert response.json()["course_id"] is None

    async def verify_price_history():
        async with create_test_database() as db:
            history = list(
                (
                    await db.scalars(
                        select(ProductPriceHistory).where(
                            ProductPriceHistory.product_id == product_id
                        )
                    )
                ).all()
            )
            assert len(history) == 1
            assert history[0].price == Decimal("15.00")
            assert history[0].effective_until is None

    asyncio.run(verify_price_history())


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": None},
        {"category_id": None},
        {"unit_price": None},
        {"sku": "removed-field"},
        {"category_id": 999999},
        {"course_id": 999999},
        {"size_id": 999999},
    ],
)
def test_edit_product_rejects_invalid_payload_or_references(
    client,
    product_references,
    payload,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product to edit",
            "unit_price": "15.00",
        },
    )
    assert create_response.status_code == 201

    response = client.put(
        f"/products/edit-product/{create_response.json()['id']}",
        json=payload,
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("reference_name", "reference_model"),
    [
        ("category_id", Category),
        ("course_id", Course),
    ],
)
def test_edit_product_rejects_inactive_category_and_course(
    client,
    create_test_database,
    product_references,
    reference_name,
    reference_model,
):
    _, category, course, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "course_id": course.id,
            "name": "Product with active references",
            "unit_price": "15.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]
    reference = category if reference_name == "category_id" else course

    async def deactivate_reference():
        async with create_test_database() as db:
            db_reference = await db.get(reference_model, reference.id)
            assert db_reference is not None
            db_reference.is_active = False
            await db.commit()

    asyncio.run(deactivate_reference())

    response = client.put(
        f"/products/edit-product/{product_id}",
        json={reference_name: reference.id},
    )

    assert response.status_code == 422


def test_edit_product_returns_not_found_for_inactive_product(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Inactive product",
            "unit_price": "15.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    async def deactivate_product():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            product.is_active = False
            await db.commit()

    asyncio.run(deactivate_product())

    response = client.put(
        f"/products/edit-product/{product_id}",
        json={"name": "Cannot update"},
    )

    assert response.status_code == 404


def test_edit_product_rolls_back_when_open_price_history_is_missing(
    client,
    create_test_database,
    product_references,
):
    _, category, _, _ = product_references
    create_response = client.post(
        "/products/add-product",
        json={
            "category_id": category.id,
            "name": "Product with missing price history",
            "unit_price": "15.00",
        },
    )
    assert create_response.status_code == 201
    product_id = create_response.json()["id"]

    async def remove_price_history():
        async with create_test_database() as db:
            await db.execute(
                delete(ProductPriceHistory).where(
                    ProductPriceHistory.product_id == product_id
                )
            )
            await db.commit()

    asyncio.run(remove_price_history())

    response = client.put(
        f"/products/edit-product/{product_id}",
        json={
            "name": "Should roll back",
            "unit_price": "20.00",
        },
    )

    assert response.status_code == 500

    async def verify_product_was_not_updated():
        async with create_test_database() as db:
            product = await db.get(Product, product_id)
            assert product is not None
            assert product.name == "Product with missing price history"
            assert product.unit_price == Decimal("15.00")

    asyncio.run(verify_product_was_not_updated())
