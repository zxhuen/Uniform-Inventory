import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Category, user
from app.modules.Categories.category_services import (
    CategoryAlreadyExists,
    CategoryNotFound,
    add_category,
    deactivate_category,
    get_categories,
    update_category,
)
from app.modules.Categories.category_schema import (
    CategoryResponse,
    CategorySchema,
    CategoryUpdateSchema,
)
from app.modules.auth.auth_services import get_current_user


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryResponse])
async def list_categories(
    db: AsyncSession = Depends(get_db),
    user_validation: user = Depends(get_current_user),
) -> list[Category]:
    try:
        return await get_categories(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve categories")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve categories.",
        ) from exc


@router.post(
    "/add-category",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    category_data: CategorySchema,
    db: AsyncSession = Depends(get_db),
    user_validation: user = Depends(get_current_user),
) -> Category:
    try:
        return await add_category(
            db,
            name=category_data.name,
            description=category_data.description,
        )
    except CategoryAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create category")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create category.",
        ) from exc


@router.put(
    "/edit-category/{id}",
    response_model=CategoryResponse,
)
async def edit_category(
    id: int,
    category_data: CategoryUpdateSchema,
    db: AsyncSession = Depends(get_db),
    user_validation: user = Depends(get_current_user),
) -> Category:
    try:
        return await update_category(db, id, category_data)
    except CategoryNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CategoryAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to update category")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update category.",
        ) from exc


@router.delete("/delete-category/{id}")
async def delete_category(
    id: int,
    db: AsyncSession = Depends(get_db),
    user_validation: user = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await deactivate_category(db, id)
        return {"detail": "Category deactivated successfully."}
    except CategoryNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to deactivate category")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to deactivate category.",
        ) from exc