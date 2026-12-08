import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import User
from app.models.enums import InventoryMovementType
from app.modules.auth.auth_services import get_current_user
from app.modules.inventory_movements.inventory_movements_schema import (
    InventoryMovementResponse,
)
from app.modules.inventory_movements.inventory_movements_services import (
    list_inventory_movements,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/inventory-movements", tags=["inventory movements"])


@router.get("", response_model=list[InventoryMovementResponse])
async def get_inventory_movements(
    product_id: int | None = Query(default=None, gt=0),
    category_id: int | None = Query(default=None, gt=0),
    movement_type: InventoryMovementType | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[InventoryMovementResponse]:
    try:
        return await list_inventory_movements(
            db,
            product_id=product_id,
            category_id=category_id,
            movement_type=movement_type,
        )
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve inventory movements")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve inventory movements.",
        ) from exc