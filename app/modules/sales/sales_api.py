import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import User
from app.modules.auth.auth_services import get_current_user
from app.modules.sales.sales_schema import SalesOrderCreateSchema, SalesOrderResponse
from app.modules.sales.sales_services import (
    SalesOrderConflictError,
    SalesOrderStudentCreateError,
    SalesOrderValidationError,
    create_sales_order,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sales-orders", tags=["sales-orders"])


@router.post("", response_model=SalesOrderResponse, status_code=status.HTTP_201_CREATED)
async def create_sales_order_endpoint(
    payload: SalesOrderCreateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SalesOrderResponse:
    try:
        order = await create_sales_order(db=db, schema=payload, current_user=current_user)
        return SalesOrderResponse.model_validate(order)
    except SalesOrderValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SalesOrderStudentCreateError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SalesOrderConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create sales order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create sales order.",
        ) from exc