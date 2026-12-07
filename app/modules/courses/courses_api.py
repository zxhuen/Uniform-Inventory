import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.models import Course, User
from app.modules.auth.auth_services import get_current_user
from app.modules.courses.courses_schema import (
    CourseCreateSchema,
    CourseResponse,
    CourseUpdateSchema,
)
from app.modules.courses.courses_services import (
    CourseAlreadyExists,
    CourseNotFound,
    add_course,
    deactivate_course,
    get_course,
    get_courses,
    update_course,
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("", response_model=list[CourseResponse])
async def list_courses(
    db: AsyncSession = Depends(get_db),
    user_validation: User = Depends(get_current_user),
) -> list[Course]:
    try:
        return await get_courses(db)
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve courses")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve courses.",
        ) from exc


@router.get("/get-course/{course_id}", response_model=CourseResponse)
async def read_course(
    course_id: int,
    db: AsyncSession = Depends(get_db),
    user_validation: User = Depends(get_current_user),
) -> Course:
    try:
        return await get_course(db, course_id)
    except CourseNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to retrieve course")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve course.",
        ) from exc


@router.post(
    "/add-course",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_course(
    course_data: CourseCreateSchema,
    db: AsyncSession = Depends(get_db),
    user_validation: User = Depends(get_current_user),
) -> Course:
    try:
        return await add_course(db, course_data)
    except CourseAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to create course")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create course.",
        ) from exc


@router.put(
    "/edit-course/{course_id}",
    response_model=CourseResponse,
)
async def edit_course(
    course_id: int,
    course_data: CourseUpdateSchema,
    db: AsyncSession = Depends(get_db),
    user_validation: User = Depends(get_current_user),
) -> Course:
    try:
        return await update_course(db, course_id, course_data)
    except CourseNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except CourseAlreadyExists as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to update course")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to update course.",
        ) from exc


@router.delete("/delete-course/{course_id}")
async def delete_course(
    course_id: int,
    db: AsyncSession = Depends(get_db),
    user_validation: User = Depends(get_current_user),
) -> dict[str, str]:
    try:
        await deactivate_course(db, course_id)
        return {"detail": "Course deactivated successfully."}
    except CourseNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except SQLAlchemyError as exc:
        logger.exception("Failed to deactivate course")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to deactivate course.",
        ) from exc