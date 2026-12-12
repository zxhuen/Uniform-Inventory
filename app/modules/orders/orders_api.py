import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import User
from app.modules.auth.auth_services import get_current_user
from app.modules.orders.orders_schema import OrderProductResponse
from app.modules.orders.orders_services import list_order_products


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("/products", response_model=list[OrderProductResponse])
async def get_order_products(
	category_id: int | None = Query(default=None, gt=0),
	db: AsyncSession = Depends(get_db),
	current_user: User = Depends(get_current_user),
) -> list[OrderProductResponse]:
	try:
		return await list_order_products(db, category_id)
	except SQLAlchemyError as exc:
		logger.exception("Failed to retrieve products for orders")
		raise HTTPException(
			status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
			detail="Unable to retrieve products for orders.",
		) from exc
