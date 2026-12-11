import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import User
from app.modules.auth.auth_services import get_current_user
from app.modules.stock_orders.stock_orders_schema import (
    OrderableProductResponse,
    StockOrderCreateResponse,
    StockOrderCreateSchema,
    StockOrderReceiveSchema,
    StockOrderReadResponse,
    StockReceiptResponse,
)
from app.modules.stock_orders.stock_orders_services import (
    StockOrderConflict,
    StockOrderInventoryRecordNotFound,
    StockOrderItemNotFound,
    StockOrderNotFound,
    StockOrderProductNotFound,
    StockOrderReceiveValidationError,
    create_stock_order,
    deactivate_stock_order,
    list_orderable_products,
    list_stock_order_receipts,
    list_stock_orders,
    receive_stock_order_items,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/stock-orders", tags=["stock orders"])


@router.get(
    "/available-products",
    response_model=list[OrderableProductResponse],
)
async def get_orderable_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrderableProductResponse]:
    try:
        return await list_orderable_products(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve orderable products")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve orderable products.",
        ) from exc


@router.get("", response_model=list[StockOrderReadResponse])
async def get_stock_orders(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[StockOrderReadResponse]:
    try:
        return await list_stock_orders(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve stock orders")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve stock orders.",
        ) from exc


@router.post(
    "/add-stock-order",
    response_model=StockOrderCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_stock_order_endpoint(
    stock_order_data: StockOrderCreateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StockOrderCreateResponse:
    try:
        return await create_stock_order(db, stock_order_data, current_user)
    except StockOrderProductNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except StockOrderConflict as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create stock order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create stock order.",
        ) from exc


@router.get(
    "/{stock_order_id}/receipts",
    response_model=list[StockReceiptResponse],
)
async def get_stock_order_receipts_endpoint(
    stock_order_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[StockReceiptResponse]:
    try:
        return await list_stock_order_receipts(db, stock_order_id)
    except StockOrderNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve stock-order receipts")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve stock-order receipts.",
        ) from exc


@router.post(
    "/{stock_order_id}/receipts",
    response_model=StockReceiptResponse,
    status_code=status.HTTP_201_CREATED,
)
async def receive_stock_order_items_endpoint(
    stock_order_id: UUID,
    receive_data: StockOrderReceiveSchema,
    idempotency_key: str = Header(min_length=1, max_length=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StockReceiptResponse:
    try:
        return await receive_stock_order_items(
            db,
            stock_order_id,
            receive_data,
            current_user,
            idempotency_key,
        )
    except StockOrderNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except StockOrderItemNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except StockOrderReceiveValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except StockOrderConflict as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except StockOrderInventoryRecordNotFound as exc:
        logger.exception("Stock-order receipt encountered missing inventory")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to receive stock order.",
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to receive stock order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to receive stock order.",
        ) from exc


@router.delete("/{stock_order_id}")
async def delete_stock_order_endpoint(
    stock_order_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await deactivate_stock_order(db, stock_order_id)
        return {"detail": "Stock order deactivated successfully."}
    except StockOrderNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to deactivate stock order")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to deactivate stock order.",
        ) from exc
