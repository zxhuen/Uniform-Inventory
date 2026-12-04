import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Category
from app.modules.Categories.category_services import (
    CategoryAlreadyExists,
    add_category,
)
from app.modules.Categories.category_schema import CategoryResponse, CategorySchema


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/categories", tags=["categories"])


@router.post(
    "/add-category",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    category_data: CategorySchema,
    db: AsyncSession = Depends(get_db),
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