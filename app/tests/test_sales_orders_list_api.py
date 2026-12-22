import asyncio
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.main import app
from app.models import (
    Category,
    Course,
    Product,
    SalesOrder,
    SalesOrderItem,
    Student,
    User,
)
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def sales_orders_fixture(client, create_test_database):
    async def create_data():
        async with create_test_database() as db:
            user = User(
                email=f"sales-orders-{uuid4()}@example.com",
                display_name="Sales Orders Test User",
                avatar_url="https://example.com/avatar.png",
            )
            course = Course(
                code=f"SOC-{uuid4().hex[:12]}",
                name="Sales Orders Test Course",
            )
            category = Category(
                name=f"Sales Orders Category {uuid4().hex[:8]}",
                description="Used by sales order list tests.",
            )
            db.add_all([user, course, category])
            await db.flush()

            student = Student(
                course_id=course.id,
                last_name="Dela Cruz",
                first_name="Juan",
                middle_initial="P",
            )
            polo = Product(
                category_id=category.id,
                name=f"Sales Orders Polo {uuid4().hex[:8]}",
                gender="Male",
                unit_price=Decimal("25.00"),
            )
            shorts = Product(
                category_id=category.id,
                name=f"Sales Orders Shorts {uuid4().hex[:8]}",
                gender="Unisex",
                unit_price=Decimal("25.00"),
            )
            db.add_all([student, polo, shorts])
            await db.flush()

            older_order = SalesOrder(
                student_id=student.student_id,
                created_by=user.id,
                reference_number=f"SALES-{uuid4()}",
                total_amount=Decimal("50.00"),
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
            newer_order = SalesOrder(
                student_id=student.student_id,
                created_by=user.id,
                reference_number=f"SALES-{uuid4()}",
                total_amount=Decimal("25.00"),
                created_at=datetime(2026, 1, 2, tzinfo=timezone.utc),
            )
            db.add_all([older_order, newer_order])
            await db.flush()

            db.add_all(
                [
                    SalesOrderItem(
                        sales_order_id=older_order.id,
                        product_id=polo.id,
                        product_name_snapshot=polo.name,
                        gender_snapshot="Male",
                        size_snapshot="M",
                        unit_price_snapshot=Decimal("25.00"),
                        quantity=2,
                        amount=Decimal("50.00"),
                    ),
                    SalesOrderItem(
                        sales_order_id=newer_order.id,
                        product_id=shorts.id,
                        product_name_snapshot=shorts.name,
                        gender_snapshot="Unisex",
                        size_snapshot="L",
                        unit_price_snapshot=Decimal("25.00"),
                        quantity=1,
                        amount=Decimal("25.00"),
                    ),
                ]
            )
            await db.commit()
            return (
                user,
                course,
                category,
                student,
                polo,
                shorts,
                older_order,
                newer_order,
            )

    data = asyncio.run(create_data())
    user, course, category, student, polo, shorts, older_order, newer_order = data
    app.dependency_overrides[get_current_user] = lambda: user
    yield data

    async def remove_data():
        async with create_test_database() as db:
            order_ids = [older_order.id, newer_order.id]
            await db.execute(
                delete(SalesOrderItem).where(
                    SalesOrderItem.sales_order_id.in_(order_ids)
                )
            )
            await db.execute(
                delete(SalesOrder).where(SalesOrder.id.in_(order_ids))
            )
            await db.execute(
                delete(Student).where(Student.student_id == student.student_id)
            )
            await db.execute(
                delete(Product).where(Product.id.in_([polo.id, shorts.id]))
            )
            await db.execute(delete(Category).where(Category.id == category.id))
            await db.execute(delete(Course).where(Course.id == course.id))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_data())
    app.dependency_overrides.pop(get_current_user, None)


def test_list_sales_orders_returns_orders_with_details(
    client,
    sales_orders_fixture,
):
    user, course, _, student, polo, shorts, older_order, newer_order = (
        sales_orders_fixture
    )

    response = client.get("/sales-orders/list-sales-order")

    assert response.status_code == 200
    orders = response.json()
    assert [order["reference_number"] for order in orders] == [
        newer_order.reference_number,
        older_order.reference_number,
    ]

    newest = orders[0]
    assert newest["id"] == str(newer_order.id)
    assert newest["student_id"] == student.student_id
    assert newest["created_by"] == str(user.id)
    assert newest["total_amount"] == "25.00"
    assert newest["payment_status"] == "unpaid"
    assert newest["fulfillment_status"] == "awaiting_stock"
    assert newest["paid_at"] is None
    assert newest["released_at"] is None

    assert newest["student"]["student_id"] == student.student_id
    assert newest["student"]["course_id"] == course.id
    assert newest["student"]["last_name"] == "Dela Cruz"
    assert newest["student"]["first_name"] == "Juan"
    assert newest["student"]["middle_initial"] == "P"

    assert newest["creator"] == {
        "id": str(user.id),
        "email": user.email,
        "display_name": "Sales Orders Test User",
        "avatar_url": "https://example.com/avatar.png",
    }

    assert len(newest["items"]) == 1
    item = newest["items"][0]
    assert item["product_id"] == shorts.id
    assert item["product_name_snapshot"] == shorts.name
    assert item["gender_snapshot"] == "Unisex"
    assert item["size_snapshot"] == "L"
    assert item["unit_price_snapshot"] == "25.00"
    assert item["quantity"] == 1
    assert item["amount"] == "25.00"

    oldest = orders[1]
    assert oldest["reference_number"] == older_order.reference_number
    assert oldest["total_amount"] == "50.00"
    assert oldest["items"][0]["product_id"] == polo.id
    assert oldest["items"][0]["quantity"] == 2


def test_list_sales_orders_requires_authentication(
    client,
    sales_orders_fixture,
):
    app.dependency_overrides.pop(get_current_user, None)
    response = client.get("/sales-orders/list-sales-order")
    assert response.status_code == 401
