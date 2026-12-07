from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Course
from app.modules.courses.courses_schema import (
    CourseCreateSchema,
    CourseUpdateSchema,
)


class CourseAlreadyExists(Exception):
    pass


class CourseNotFound(Exception):
    pass


def _is_duplicate_course_code(error: IntegrityError) -> bool:
    if getattr(error.orig, "sqlstate", None) == "23505":
        return True

    return str(error.orig) == "UNIQUE constraint failed: courses.code"


async def get_courses(db: AsyncSession) -> list[Course]:
    result = await db.execute(
        select(Course)
        .where(Course.is_active.is_(True))
        .order_by(Course.name, Course.id)
    )
    return list(result.scalars().all())


async def get_course(db: AsyncSession, course_id: int) -> Course:
    result = await db.execute(select(Course).where(Course.id == course_id))
    course = result.scalar_one_or_none()
    if course is None or not course.is_active:
        raise CourseNotFound(f"Course with id {course_id} was not found.")
    return course


async def add_course(
    db: AsyncSession,
    course_data: CourseCreateSchema,
) -> Course:
    validated_data = CourseCreateSchema.model_validate(course_data)
    course = Course(code=validated_data.code, name=validated_data.name)

    try:
        db.add(course)
        await db.commit()
        await db.refresh(course)
        return course
    
    except IntegrityError as error:
        await db.rollback()
        if _is_duplicate_course_code(error):
            raise CourseAlreadyExists(
                f"Course code '{validated_data.code}' already exists."
            ) from error
        raise


async def update_course(
    db: AsyncSession,
    course_id: int,
    course_data: CourseUpdateSchema,
) -> Course:
    result = await db.execute(
        select(Course)
        .where(Course.id == course_id)
        .with_for_update()
    )
    course = result.scalar_one_or_none()
    if course is None or not course.is_active:
        raise CourseNotFound(f"Course with id {course_id} was not found.")

    if course_data.code is not None:
        course.code = course_data.code
    if course_data.name is not None:
        course.name = course_data.name

    try:
        await db.commit()
        await db.refresh(course)
        return course
    except IntegrityError as error:
        await db.rollback()
        if _is_duplicate_course_code(error):
            raise CourseAlreadyExists(
                f"Course code '{course_data.code}' already exists."
            ) from error
        raise


async def deactivate_course(db: AsyncSession, course_id: int) -> None:
    result = await db.execute(
        select(Course)
        .where(Course.id == course_id)
        .with_for_update()
    )
    course = result.scalar_one_or_none()
    if course is None:
        raise CourseNotFound(f"Course with id {course_id} was not found.")
    if not course.is_active:
        return

    course.is_active = False
    await db.commit()