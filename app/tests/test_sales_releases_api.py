import asyncio
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, func, select

from app.main import app
from app.models import (
    Category,
    Course,
    Inventory,
    InventoryMovement,
    InventoryMovementType,
    Product,
    SalesOrder,
    SalesOrderItem,
    SalesRelease,
    SalesReleaseItem,
    Student,
    User,
)
from app.modules.auth.auth_services import get_current_user


@pytest.fixture
def sales_release_fixture(client, create_test_database):
    async def create_data():
        async with create_test_database() as db:
            user = User(
                email=f"sales-release-{uuid4()}@example.com",
                display_name="Sales Release Test User",
            )
            course = Course(
                code=f"SRL-{uuid4().hex[:12]}",
                name="Sales Release Test Course",
            )
            category = Category(
                name=f"Sales Release Category {uuid4().hex[:8]}",
                description="Used by sales release tests.",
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
                name=f"Sales Release Polo {uuid4().hex[:8]}",
                gender="Male",
                unit_price=Decimal("25.00"),
            )
            shorts = Product(
                category_id=category.id,
                name=f"Sales Release Shorts {uuid4().hex[:8]}",
                gender="Unisex",
                unit_price=Decimal("30.00"),
            )
            extra_product = Product(
                category_id=category.id,
                name=f"Sales Release Extra {uuid4().hex[:8]}",
                gender="Unisex",
                unit_price=Decimal("20.00"),
            )
            db.add_all([student, polo, shorts, extra_product])
            await db.flush()

            order = SalesOrder(
                student_id=student.student_id,
                created_by=user.id,
                reference_number=f"REL-{uuid4()}",
                total_amount=Decimal("185.00"),
            )
            db.add(order)
            await db.flush()

            polo_item = SalesOrderItem(
                sales_order_id=order.id,
                product_id=polo.id,
                product_name_snapshot=polo.name,
                gender_snapshot="Male",
                unit_price_snapshot=Decimal("25.00"),
                quantity=5,
                amount=Decimal("125.00"),
            )
            shorts_item = SalesOrderItem(
                sales_order_id=order.id,
                product_id=shorts.id,
                product_name_snapshot=shorts.name,
                gender_snapshot="Unisex",
                unit_price_snapshot=Decimal("30.00"),
                quantity=2,
                amount=Decimal("60.00"),
            )
            db.add_all([polo_item, shorts_item])
            await db.flush()

            db.add_all(
                [
                    Inventory(
                        product_id=polo.id,
                        on_hand_quantity=10,
                        reserved_quantity=4,
                    ),
                    Inventory(
                        product_id=shorts.id,
                        on_hand_quantity=10,
                        reserved_quantity=0,
                    ),
                    Inventory(
                        product_id=extra_product.id,
                        on_hand_quantity=10,
                        reserved_quantity=0,
                    ),
                ]
            )
            await db.commit()
            return {
                "user": user,
                "course": course,
                "category": category,
                "student": student,
                "order": order,
                "polo": polo,
                "shorts": shorts,
                "extra_product": extra_product,
                "polo_item": polo_item,
                "shorts_item": shorts_item,
            }

    data = asyncio.run(create_data())
    app.dependency_overrides[get_current_user] = lambda: data["user"]
    yield data

    async def remove_data():
        async with create_test_database() as db:
            order_ids = select(SalesOrder.id).where(
                SalesOrder.student_id == data["student"].student_id
            )
            release_ids = select(SalesRelease.id).where(
                SalesRelease.sales_order_id.in_(order_ids)
            )
            await db.execute(
                delete(InventoryMovement).where(
                    InventoryMovement.created_by == data["user"].id
                )
            )
            await db.execute(
                delete(SalesReleaseItem).where(
                    SalesReleaseItem.sales_release_id.in_(release_ids)
                )
            )
            await db.execute(
                delete(SalesRelease).where(
                    SalesRelease.sales_order_id.in_(order_ids)
                )
            )
            await db.execute(
                delete(SalesOrderItem).where(
                    SalesOrderItem.sales_order_id.in_(order_ids)
                )
            )
            await db.execute(
                delete(SalesOrder).where(
                    SalesOrder.student_id == data["student"].student_id
                )
            )
            product_ids = [
                data["polo"].id,
                data["shorts"].id,
                data["extra_product"].id,
            ]
            await db.execute(
                delete(Inventory).where(
                    Inventory.product_id.in_(product_ids)
                )
            )
            await db.execute(
                delete(Student).where(
                    Student.student_id == data["student"].student_id
                )
            )
            await db.execute(
                delete(Product).where(Product.id.in_(product_ids))
            )
            await db.execute(
                delete(Category).where(Category.id == data["category"].id)
            )
            await db.execute(
                delete(Course).where(Course.id == data["course"].id)
            )
            await db.execute(
                delete(User).where(User.id == data["user"].id)
            )
            await db.commit()

    asyncio.run(remove_data())
    app.dependency_overrides.pop(get_current_user, None)


def test_partial_then_complete_release_updates_status_inventory_and_movements(
    client,
    create_test_database,
    sales_release_fixture,
):
    data = sales_release_fixture
    order = data["order"]
    polo = data["polo"]
    shorts = data["shorts"]

    first_response = client.post(
        f"/sales-orders/{order.id}/releases",
        json={
            "items": [{"product_id": polo.id, "quantity": 2}],
            "notes": "First partial release",
        },
    )
    assert first_response.status_code == 201
    first_release = first_response.json()
    assert UUID(first_release["id"])
    assert first_release["sales_order_id"] == str(order.id)
    assert first_release["released_by"] == str(data["user"].id)
    assert first_release["notes"] == "First partial release"
    assert first_release["fulfillment_status"] == "partially_released"
    assert first_release["released_at"] is not None
    assert first_release["items"] == [
        {
            "id": first_release["items"][0]["id"],
            "sales_order_item_id": data["polo_item"].id,
            "product_id": polo.id,
            "quantity_released": 2,
        }
    ]

    async def verify_partial_state():
        async with create_test_database() as db:
            saved_order = await db.get(SalesOrder, order.id)
            polo_inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == polo.id)
            )
            movements = list(
                (
                    await db.scalars(
                        select(InventoryMovement).where(
                            InventoryMovement.created_by == data["user"].id
                        )
                    )
                ).all()
            )
            assert saved_order.fulfillment_status == "partially_released"
            assert saved_order.released_at is None
            assert polo_inventory.on_hand_quantity == 8
            assert polo_inventory.reserved_quantity == 2
            assert len(movements) == 1
            movement = movements[0]
            assert movement.product_id == polo.id
            assert movement.movement_type == InventoryMovementType.sale
            assert movement.quantity == -2
            assert movement.sales_order_item_id == data["polo_item"].id

    asyncio.run(verify_partial_state())

    over_release_response = client.post(
        f"/sales-orders/{order.id}/releases",
        json={"items": [{"product_id": polo.id, "quantity": 4}]},
    )
    assert over_release_response.status_code == 422

    second_response = client.post(
        f"/sales-orders/{order.id}/releases",
        json={
            "items": [
                {"product_id": polo.id, "quantity": 3},
                {"product_id": shorts.id, "quantity": 2},
            ]
        },
    )
    assert second_response.status_code == 201
    second_release = second_response.json()
    assert second_release["fulfillment_status"] == "released"
    assert {
        item["product_id"] for item in second_release["items"]
    } == {polo.id, shorts.id}

    async def verify_complete_state():
        async with create_test_database() as db:
            saved_order = await db.get(SalesOrder, order.id)
            polo_inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == polo.id)
            )
            shorts_inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == shorts.id)
            )
            release_count = await db.scalar(
                select(func.count(SalesRelease.id)).where(
                    SalesRelease.sales_order_id == order.id
                )
            )
            movement_count = await db.scalar(
                select(func.count(InventoryMovement.id)).where(
                    InventoryMovement.created_by == data["user"].id
                )
            )
            assert saved_order.fulfillment_status == "released"
            assert saved_order.released_at is not None
            assert polo_inventory.on_hand_quantity == 5
            assert polo_inventory.reserved_quantity == 0
            assert shorts_inventory.on_hand_quantity == 8
            assert shorts_inventory.reserved_quantity == 0
            assert release_count == 2
            assert movement_count == 3

    asyncio.run(verify_complete_state())

    list_response = client.get("/sales-orders/list-sales-order")
    assert list_response.status_code == 200
    listed_order = next(
        item
        for item in list_response.json()
        if item["id"] == str(order.id)
    )
    assert listed_order["fulfillment_status"] == "released"
    assert listed_order["released_at"] is not None


def test_create_sales_release_rejects_invalid_payloads_and_references(
    client,
    create_test_database,
    sales_release_fixture,
):
    data = sales_release_fixture
    order = data["order"]
    polo = data["polo"]

    invalid_payloads = [
        {"items": []},
        {"items": [{"product_id": polo.id, "quantity": 0}]},
        {
            "items": [
                {"product_id": polo.id, "quantity": 1},
                {"product_id": polo.id, "quantity": 1},
            ]
        },
        {"items": [{"product_id": polo.id, "quantity": 6}]},
    ]
    for payload in invalid_payloads:
        response = client.post(
            f"/sales-orders/{order.id}/releases",
            json=payload,
        )
        assert response.status_code == 422

    missing_order_response = client.post(
        f"/sales-orders/{uuid4()}/releases",
        json={"items": [{"product_id": polo.id, "quantity": 1}]},
    )
    assert missing_order_response.status_code == 404

    extra_product_response = client.post(
        f"/sales-orders/{order.id}/releases",
        json={
            "items": [
                {
                    "product_id": data["extra_product"].id,
                    "quantity": 1,
                }
            ]
        },
    )
    assert extra_product_response.status_code == 404

    async def verify_no_writes():
        async with create_test_database() as db:
            saved_order = await db.get(SalesOrder, order.id)
            polo_inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == polo.id)
            )
            release_count = await db.scalar(select(func.count(SalesRelease.id)))
            movement_count = await db.scalar(
                select(func.count(InventoryMovement.id))
            )
            assert saved_order.fulfillment_status == "awaiting_stock"
            assert saved_order.released_at is None
            assert polo_inventory.on_hand_quantity == 10
            assert polo_inventory.reserved_quantity == 4
            assert release_count == 0
            assert movement_count == 0

    asyncio.run(verify_no_writes())


def test_create_sales_release_rolls_back_when_stock_is_insufficient(
    client,
    create_test_database,
    sales_release_fixture,
):
    data = sales_release_fixture
    order = data["order"]
    polo = data["polo"]

    async def reduce_inventory():
        async with create_test_database() as db:
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == polo.id)
            )
            inventory.on_hand_quantity = 1
            await db.commit()

    asyncio.run(reduce_inventory())

    response = client.post(
        f"/sales-orders/{order.id}/releases",
        json={"items": [{"product_id": polo.id, "quantity": 2}]},
    )
    assert response.status_code == 422

    async def verify_rollback():
        async with create_test_database() as db:
            saved_order = await db.get(SalesOrder, order.id)
            inventory = await db.scalar(
                select(Inventory).where(Inventory.product_id == polo.id)
            )
            release_count = await db.scalar(select(func.count(SalesRelease.id)))
            release_item_count = await db.scalar(
                select(func.count(SalesReleaseItem.id))
            )
            movement_count = await db.scalar(
                select(func.count(InventoryMovement.id))
            )
            assert saved_order.fulfillment_status == "awaiting_stock"
            assert inventory.on_hand_quantity == 1
            assert inventory.reserved_quantity == 4
            assert release_count == 0
            assert release_item_count == 0
            assert movement_count == 0

    asyncio.run(verify_rollback())


def test_create_sales_release_requires_authentication(
    client,
    sales_release_fixture,
):
    data = sales_release_fixture
    app.dependency_overrides.pop(get_current_user, None)
    response = client.post(
        f"/sales-orders/{data['order'].id}/releases",
        json={
            "items": [
                {
                    "product_id": data["polo"].id,
                    "quantity": 1,
                }
            ]
        },
    )
    assert response.status_code == 401
