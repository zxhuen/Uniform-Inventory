import logging

from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Category, Course, Product, Size, User
from app.modules.auth.auth_services import get_current_user
from app.modules.products.products_schema import (
    ProductCreateSchema,
    ProductFormOptionsResponse,
    ProductPriceHistoryResponse,
    ProductResponse,
    ProductUpdateSchema,
)
from app.modules.products.products_services import (
    InvalidProductGender,
    ProductAlreadyExists,
    ProductNotFound,
    ProductPriceHistoryNotFound,
    ProductReferenceNotFound,
    add_product,
    deactivate_product,
    get_all_products,
    get_product_price_history,
    get_products,
    update_product,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/products", tags=["products"])


@router.get("/form-options", response_model=ProductFormOptionsResponse)
async def get_product_form_options(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProductFormOptionsResponse:
    try:
        categories = await db.scalars(
            select(Category)
            .where(Category.is_active.is_(True))
            .order_by(Category.name, Category.id)
        )
        sizes = await db.scalars(
            select(Size)
            .where(Size.is_active.is_(True))
            .order_by(Size.name, Size.id)
        )
        courses = await db.scalars(
            select(Course)
            .where(Course.is_active.is_(True))
            .order_by(Course.name, Course.id)
        )
        return ProductFormOptionsResponse(
            categories=list(categories.all()),
            sizes=list(sizes.all()),
            courses=list(courses.all()),
        )
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve product form options")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve product form options.",
        ) from exc


@router.get("", response_model=list[ProductResponse])
async def list_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Product]:
    try:
        return await get_products(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve products")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve products.",
        ) from exc


@router.get("/list-all", response_model=list[ProductResponse])
async def list_all_products(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Product]:
    try:
        return await get_all_products(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve all products")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve products.",
        ) from exc


@router.get(
    "/{product_id}/price-history",
    response_model=list[ProductPriceHistoryResponse],
)
async def list_product_price_history(
    product_id: int = Path(gt=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ProductPriceHistoryResponse]:
    try:
        return await get_product_price_history(db, product_id)
    except ProductNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve product price history")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve product price history.",
        ) from exc


@router.post(
    "/add-product",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(
    product_data: ProductCreateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Product:
    try:
        return await add_product(db, product_data, current_user)
    except ProductAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ProductReferenceNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except InvalidProductGender as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create product")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create product.",
        ) from exc


@router.put(
    "/edit-product/{product_id}",
    response_model=ProductResponse,
)
async def edit_product(
    product_id: int,
    product_data: ProductUpdateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Product:
    try:
        return await update_product(db, product_id, product_data)
    except ProductAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except ProductNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except ProductReferenceNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except ProductPriceHistoryNotFound as exc:
        logger.exception("Product price history is inconsistent")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update product.",
        ) from exc
    except InvalidProductGender as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to update product")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update product.",
        ) from exc


@router.delete("/delete-product/{product_id}")
async def delete_product(
    product_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await deactivate_product(db, product_id)
        return {"detail": "Product deactivated successfully."}
    except ProductNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to deactivate product")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to deactivate product.",
        ) from exc
