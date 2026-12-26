import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import User
from app.modules.auth.auth_services import get_current_user
from app.modules.sales.sales_schema import (
    SalesOrderCreateSchema,
    SalesOrderDetailResponse,
    SalesOrderResponse,
    SalesProductOptionsResponse,
    SalesProductResponse,
    SalesReleaseCreateSchema,
    SalesReleaseResponse,
)
from app.modules.sales.sales_release_services import (
    SalesReleaseConflictError,
    SalesReleaseItemNotFoundError,
    SalesReleaseOrderNotFoundError,
    SalesReleaseValidationError,
    create_sales_release,
)
from app.modules.sales.sales_services import (
    SalesOrderConflictError,
    SalesOrderStudentCreateError,
    SalesOrderValidationError,
    create_sales_order,
    list_sales_orders,
    list_sales_product_options,
    list_sales_products,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sales-orders", tags=["sales-orders"])


@router.get("/products", response_model=list[SalesProductResponse])
async def list_products_for_sales_endpoint(
    gender: str | None = Query(default=None, min_length=1),
    size_id: int | None = Query(default=None, gt=0),
    category_id: int | None = Query(default=None, gt=0),
    course_id: int | None = Query(default=None, gt=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SalesProductResponse]:
    try:
        products = await list_sales_products(
            db=db,
            gender=gender,
            size_id=size_id,
            category_id=category_id,
            course_id=course_id,
        )
        return [SalesProductResponse.model_validate(product) for product in products]
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve products for sales")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve products for sales.",
        ) from exc


@router.get("/products/options", response_model=SalesProductOptionsResponse)
async def list_product_filter_options_endpoint(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SalesProductOptionsResponse:
    try:
        return await list_sales_product_options(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve product filter options")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve product options.",
        ) from exc


@router.get("/list-sales-order", response_model=list[SalesOrderDetailResponse])
async def list_sales_orders_endpoint(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SalesOrderDetailResponse]:
    try:
        orders = await list_sales_orders(db)
        return [
            SalesOrderDetailResponse.model_validate(order) for order in orders
        ]
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve sales orders")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve sales orders.",
        ) from exc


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


@router.post(
    "/{sales_order_id}/releases",
    response_model=SalesReleaseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_sales_release_endpoint(
    sales_order_id: UUID,
    payload: SalesReleaseCreateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SalesReleaseResponse:
    try:
        return await create_sales_release(
            db=db,
            sales_order_id=sales_order_id,
            schema=payload,
            current_user=current_user,
        )
    except (
        SalesReleaseOrderNotFoundError,
        SalesReleaseItemNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SalesReleaseValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SalesReleaseConflictError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create sales release")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create sales release.",
        ) from exc