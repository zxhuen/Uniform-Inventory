import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Inventory, User
from app.modules.auth.auth_services import get_current_user
from app.modules.inventory.inventory_schema import (
    AddStockSchema,
    InventoryProductResponse,
    InventoryResponse,
)
from app.modules.inventory.inventory_services import (
    InventoryProductNotFound,
    InventoryRecordNotFound,
    add_stock,
    list_inventory,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/inventory", tags=["inventory"])


@router.get("", response_model=list[InventoryProductResponse])
async def get_inventory(
    category_id: int | None = Query(default=None, gt=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InventoryProductResponse]:
    try:
        return await list_inventory(db, category_id)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve inventory")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve inventory.",
        ) from exc


@router.post(
    "/add-stock",
    response_model=InventoryResponse,
    status_code=status.HTTP_200_OK,
)
async def create_stock_in(
    stock_data: AddStockSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Inventory:
    try:
        return await add_stock(db, stock_data, current_user)
    except InventoryProductNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InventoryRecordNotFound as exc:
        logger.exception("Inventory record is missing for stock-in")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to add stock.",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to add stock")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to add stock.",
        ) from exc