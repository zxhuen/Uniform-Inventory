import asyncio
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.main import app
from app.models import Category, Course, Product, Size, User
from app.modules.auth.auth_services import get_current_user


def _make_product(
    *,
    category_id: int,
    size_id: int | None,
    name: str,
    gender: str,
    course_id: int | None = None,
    is_active: bool = True,
) -> Product:
    return Product(
        category_id=category_id,
        course_id=course_id,
        name=name,
        gender=gender,
        size_id=size_id,
        unit_price=Decimal("25.00"),
        is_active=is_active,
    )


@pytest.fixture
def sales_products_fixture(client, create_test_database):
    async def create_data():
        async with create_test_database() as db:
            user = User(
                email=f"sales-products-{uuid4()}@example.com",
                display_name="Sales Products Test User",
            )
            polo_category = Category(
                name=f"Polo-{uuid4().hex[:8]}",
                description="Uniform polos.",
            )
            shorts_category = Category(
                name=f"Shorts-{uuid4().hex[:8]}",
                description="Uniform shorts.",
            )
            course_a = Course(
                code=f"CA-{uuid4().hex[:8]}",
                name=f"A Course-{uuid4().hex[:8]}",
            )
            course_b = Course(
                code=f"CB-{uuid4().hex[:8]}",
                name=f"B Course-{uuid4().hex[:8]}",
            )
            small = Size(name=f"S{uuid4().hex[:8]}")
            medium = Size(name=f"M{uuid4().hex[:8]}")
            db.add_all(
                [
                    user,
                    polo_category,
                    shorts_category,
                    course_a,
                    course_b,
                    small,
                    medium,
                ]
            )
            await db.flush()

            db.add_all(
                [
                    _make_product(
                        category_id=polo_category.id,
                        course_id=course_a.id,
                        size_id=small.id,
                        name="AAA Polo",
                        gender="Male",
                    ),
                    _make_product(
                        category_id=polo_category.id,
                        course_id=course_a.id,
                        size_id=medium.id,
                        name="BBB Polo",
                        gender="Female",
                    ),
                    _make_product(
                        category_id=shorts_category.id,
                        course_id=course_b.id,
                        size_id=medium.id,
                        name="CCC Shorts",
                        gender="Unisex",
                    ),
                    _make_product(
                        category_id=polo_category.id,
                        course_id=course_a.id,
                        size_id=small.id,
                        name="DDD Archived Polo",
                        gender="Male",
                        is_active=False,
                    ),
                ]
            )
            await db.commit()
            return (
                (polo_category, shorts_category),
                (small, medium),
                (course_a, course_b),
                user,
            )

    categories, sizes, courses, user = asyncio.run(create_data())
    app.dependency_overrides[get_current_user] = lambda: user
    yield categories, sizes, ["AAA Polo", "BBB Polo", "CCC Shorts"], courses

    async def remove_data():
        async with create_test_database() as db:
            category_ids = [category.id for category in categories]
            await db.execute(
                delete(Product).where(Product.category_id.in_(category_ids))
            )
            await db.execute(
                delete(Category).where(Category.id.in_(category_ids))
            )
            await db.execute(
                delete(Course).where(Course.id.in_([course.id for course in courses]))
            )
            await db.execute(
                delete(Size).where(Size.id.in_([size.id for size in sizes]))
            )
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_data())
    app.dependency_overrides.pop(get_current_user, None)


def test_list_sales_products_returns_active_products_with_category_and_size(
    client,
    create_test_database,
    sales_products_fixture,
):
    categories, sizes, expected_names, courses = sales_products_fixture

    response = client.get("/sales-orders/products")

    assert response.status_code == 200
    products = response.json()
    assert [product["name"] for product in products] == expected_names

    polo = products[0]
    assert polo["category"] == {
        "id": categories[0].id,
        "name": categories[0].name,
        "description": "Uniform polos.",
    }
    assert polo["course_id"] == courses[0].id
    assert polo["size"] == {
        "id": sizes[0].id,
        "name": sizes[0].name,
        "is_active": True,
    }
    assert polo["category_id"] == categories[0].id
    assert polo["size_id"] == sizes[0].id
    assert polo["gender"] == "Male"
    assert polo["unit_price"] == "25.00"
    assert polo["is_active"] is True


def test_list_sales_products_filters_by_gender_case_insensitively(
    client,
    sales_products_fixture,
):
    response = client.get("/sales-orders/products", params={"gender": "male"})

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == [
        "AAA Polo",
    ]


def test_list_sales_products_filters_by_size_id(
    client,
    sales_products_fixture,
):
    _, sizes, _, _ = sales_products_fixture

    response = client.get("/sales-orders/products", params={"size_id": sizes[1].id})

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == [
        "BBB Polo",
        "CCC Shorts",
    ]


def test_list_sales_products_filters_by_category_id(
    client,
    sales_products_fixture,
):
    categories, _, _, _ = sales_products_fixture

    response = client.get(
        "/sales-orders/products",
        params={"category_id": categories[1].id},
    )

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == ["CCC Shorts"]


def test_list_sales_products_filters_by_course_id(
    client,
    sales_products_fixture,
):
    categories, sizes, _, courses = sales_products_fixture

    response = client.get(
        "/sales-orders/products",
        params={"course_id": courses[1].id},
    )

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == ["CCC Shorts"]

    response = client.get(
        "/sales-orders/products",
        params={"course_id": courses[0].id},
    )

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == [
        "AAA Polo",
        "BBB Polo",
    ]


def test_list_sales_products_combines_filters(
    client,
    sales_products_fixture,
):
    categories, sizes, _, courses = sales_products_fixture

    response = client.get(
        "/sales-orders/products",
        params={
            "gender": "Male",
            "size_id": sizes[0].id,
            "category_id": categories[0].id,
            "course_id": courses[0].id,
        },
    )

    assert response.status_code == 200
    assert [product["name"] for product in response.json()] == ["AAA Polo"]


def test_list_sales_products_rejects_invalid_filters(
    client,
    sales_products_fixture,
):
    for params in (
        {"gender": ""},
        {"size_id": 0},
        {"category_id": -1},
        {"course_id": 0},
    ):
        response = client.get("/sales-orders/products", params=params)
        assert response.status_code == 422


def test_list_sales_products_requires_authentication(
    client,
    sales_products_fixture,
):
    app.dependency_overrides.pop(get_current_user, None)
    response = client.get("/sales-orders/products")
    assert response.status_code == 401


def test_list_sales_product_options_returns_active_filter_values(
    client,
    sales_products_fixture,
):
    categories, sizes, _, courses = sales_products_fixture
    expected_sizes = sorted(sizes, key=lambda size: (size.name, size.id))

    response = client.get("/sales-orders/products/options")

    assert response.status_code == 200
    payload = response.json()
    assert set(payload) == {"categories", "sizes", "courses", "genders"}

    option_category_ids = [category["id"] for category in payload["categories"]]
    assert categories[0].id in option_category_ids
    assert categories[1].id in option_category_ids
    polo_option = next(
        category
        for category in payload["categories"]
        if category["id"] == categories[0].id
    )
    assert polo_option["name"] == categories[0].name
    assert polo_option["description"] == "Uniform polos."

    option_sizes = {size["id"]: size for size in payload["sizes"]}
    for expected_size in expected_sizes:
        assert expected_size.id in option_sizes
        assert option_sizes[expected_size.id]["name"] == expected_size.name
        assert option_sizes[expected_size.id]["is_active"] is True

    option_courses = {course["id"]: course for course in payload["courses"]}
    for course in courses:
        assert option_courses[course.id] == {
            "id": course.id,
            "code": course.code,
            "name": course.name,
            "is_active": True,
        }

    assert {"Female", "Male", "Unisex"}.issubset(set(payload["genders"]))


def test_list_sales_product_options_includes_genders_from_inactive_products(
    client,
    create_test_database,
    sales_products_fixture,
):
    categories, sizes, _, _ = sales_products_fixture

    async def add_inactive_product():
        async with create_test_database() as db:
            db.add(
                _make_product(
                    category_id=categories[0].id,
                    size_id=sizes[0].id,
                    name="FFF Archived Polo",
                    gender="Archived",
                    is_active=False,
                )
            )
            await db.commit()

    asyncio.run(add_inactive_product())

    response = client.get("/sales-orders/products/options")

    assert response.status_code == 200
    assert "Archived" in response.json()["genders"]


def test_list_sales_product_options_excludes_inactive_size(
    client,
    create_test_database,
    sales_products_fixture,
):
    categories, _, _, _ = sales_products_fixture
    inactive_size_id = None

    async def add_inactive_size():
        nonlocal inactive_size_id
        async with create_test_database() as db:
            inactive_size = Size(
                name=f"Z{uuid4().hex[:8]}",
                is_active=False,
            )
            db.add(inactive_size)
            await db.flush()
            inactive_size_id = inactive_size.id
            db.add(
                _make_product(
                    category_id=categories[0].id,
                    size_id=inactive_size.id,
                    name="GGG Inactive Size Polo",
                    gender="Male",
                )
            )
            await db.commit()

    asyncio.run(add_inactive_size())

    response = client.get("/sales-orders/products/options")

    assert response.status_code == 200
    assert inactive_size_id not in {
        size["id"] for size in response.json()["sizes"]
    }

    async def remove_inactive_size():
        async with create_test_database() as db:
            await db.execute(
                delete(Product).where(Product.size_id == inactive_size_id)
            )
            await db.execute(delete(Size).where(Size.id == inactive_size_id))
            await db.commit()

    asyncio.run(remove_inactive_size())


def test_list_sales_product_options_requires_authentication(
    client,
    sales_products_fixture,
):
    app.dependency_overrides.pop(get_current_user, None)
    response = client.get("/sales-orders/products/options")
    assert response.status_code == 401


def test_list_sales_products_includes_null_size(
    client,
    create_test_database,
    sales_products_fixture,
):
    categories, _, _, _ = sales_products_fixture

    async def add_product_without_size():
        async with create_test_database() as db:
            db.add(
                _make_product(
                    category_id=categories[0].id,
                    size_id=None,
                    name="EEE No Size",
                    gender="Unisex",
                )
            )
            await db.commit()

    asyncio.run(add_product_without_size())

    response = client.get(
        "/sales-orders/products",
        params={"gender": "Unisex"},
    )

    assert response.status_code == 200
    products = {product["name"]: product for product in response.json()}
    assert set(products) == {"CCC Shorts", "EEE No Size"}
    assert products["EEE No Size"]["size"] is None
    assert products["CCC Shorts"]["size"] is not None
