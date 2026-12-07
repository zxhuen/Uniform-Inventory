import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Size, User
from app.modules.auth.auth_services import get_current_user
from app.modules.size.size_schema import (
    SizeCreateSchema,
    SizeResponse,
    SizeUpdateSchema,
)
from app.modules.size.size_services import (
    SizeAlreadyExists,
    SizeNotFound,
    add_size,
    deactivate_size,
    get_size,
    get_sizes,
    update_size,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/sizes", tags=["sizes"])


@router.get("", response_model=list[SizeResponse])
async def list_sizes(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Size]:
    try:
        return await get_sizes(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve sizes")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve sizes.",
        ) from exc


@router.get("/get-size/{size_id}", response_model=SizeResponse)
async def read_size(
    size_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Size:
    try:
        return await get_size(db, size_id)
    except SizeNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve size")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve size.",
        ) from exc


@router.post(
    "/add-size",
    response_model=SizeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_size(
    size_data: SizeCreateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Size:
    try:
        return await add_size(db, size_data)
    except SizeAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create size")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create size.",
        ) from exc


@router.put(
    "/edit-size/{size_id}",
    response_model=SizeResponse,
)
async def edit_size(
    size_id: int,
    size_data: SizeUpdateSchema,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Size:
    try:
        return await update_size(db, size_id, size_data)
    except SizeNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SizeAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to update size")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update size.",
        ) from exc


@router.delete("/delete-size/{size_id}")
async def delete_size(
    size_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await deactivate_size(db, size_id)
        return {"detail": "Size deactivated successfully."}
    except SizeNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to deactivate size")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to deactivate size.",
        ) from exc