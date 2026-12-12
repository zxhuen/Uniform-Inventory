from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category, Inventory, Product
from app.modules.Categories.category_schema import CategoryResponse
from app.modules.orders.orders_schema import OrderProductResponse
from app.modules.inventory.inventory_schema import InventoryResponse
from app.modules.products.products_schema import ProductResponse


async def list_order_products(
	db: AsyncSession,
	category_id: int | None = None,
) -> list[OrderProductResponse]:
	statement = (
		select(Product, Inventory, Category)
		.join(Inventory, Inventory.product_id == Product.id)
		.join(Category, Category.id == Product.category_id)
		.where(
			Product.is_active.is_(True),
			Category.is_active.is_(True),
		)
		.order_by(Product.name, Product.id)
	)
	if category_id is not None:
		statement = statement.where(Product.category_id == category_id)

	result = await db.execute(statement)
	return [
		OrderProductResponse(
			product=ProductResponse.model_validate(product),
			inventory=InventoryResponse.model_validate(inventory),
			category=CategoryResponse.model_validate(category),
		)
		for product, inventory, category in result.all()
	]
