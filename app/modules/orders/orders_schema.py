from pydantic import BaseModel

from app.modules.Categories.category_schema import CategoryResponse
from app.modules.inventory.inventory_schema import InventoryResponse
from app.modules.products.products_schema import ProductResponse


class OrderProductResponse(BaseModel):
	product: ProductResponse
	inventory: InventoryResponse
	category: CategoryResponse
