import asyncio
from uuid import uuid4

from sqlalchemy import delete, select

from app.main import app
from app.models import Category, Inventory, Product, User
from app.modules.auth.auth_services import get_current_user


def test_list_order_products_includes_inventory_reservations(
    client,
    create_test_database,
    cleanup,
):
    async def create_product():
        async with create_test_database() as db:
            user = User(
                email=f"orders-{uuid4()}@example.com",
                display_name="Orders API Test User",
            )
            category = Category(name=f"Orders test category {uuid4()}")
            db.add_all([user, category])
            await db.flush()

            product = Product(
                category_id=category.id,
                name="Order API test product",
                unit_price=10,
            )
            db.add(product)
            await db.flush()
            inventory = Inventory(
                product_id=product.id,
                on_hand_quantity=14,
                reserved_quantity=10,
            )
            db.add(inventory)
            await db.commit()
            return user, category, product

    user, category, product = asyncio.run(create_product())
    app.dependency_overrides[get_current_user] = lambda: user

    response = client.get(
        "/orders/products",
        params={"category_id": category.id},
    )

    assert response.status_code == 200
    product_result = next(
        item for item in response.json() if item["product"]["id"] == product.id
    )
    assert product_result["product"]["name"] == "Order API test product"
    assert product_result["category"]["id"] == category.id
    assert product_result["category"]["name"] == category.name
    assert product_result["inventory"]["on_hand_quantity"] == 14
    assert product_result["inventory"]["reserved_quantity"] == 10

    async def remove_product():
        async with create_test_database() as db:
            await db.execute(delete(Inventory).where(Inventory.product_id == product.id))
            await db.execute(delete(Product).where(Product.id == product.id))
            await db.execute(delete(Category).where(Category.id == category.id))
            await db.execute(delete(User).where(User.id == user.id))
            await db.commit()

    asyncio.run(remove_product())