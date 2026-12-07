from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Size
from app.modules.size.size_schema import SizeCreateSchema, SizeUpdateSchema


class SizeAlreadyExists(Exception):
    pass


class SizeNotFound(Exception):
    pass


def _is_duplicate_size_name(error: IntegrityError) -> bool:
    if getattr(error.orig, "sqlstate", None) == "23505":
        return True
    return str(error.orig) == "UNIQUE constraint failed: sizes.name"


async def get_sizes(db: AsyncSession) -> list[Size]:
    result = await db.execute(
        select(Size)
        .where(Size.is_active.is_(True))
        .order_by(Size.name, Size.id)
    )
    return list(result.scalars().all())


async def get_size(db: AsyncSession, size_id: int) -> Size:
    size = await db.get(Size, size_id)
    if size is None or not size.is_active:
        raise SizeNotFound(f"Size with id {size_id} was not found.")
    return size


async def add_size(db: AsyncSession, size_data: SizeCreateSchema) -> Size:
    validated_data = SizeCreateSchema.model_validate(size_data)
    existing_size = await db.scalar(
        select(Size).where(Size.name == validated_data.name)
    )
    if existing_size is not None:
        raise SizeAlreadyExists(f"Size '{validated_data.name}' already exists.")

    size = Size(name=validated_data.name)
    try:
        db.add(size)
        await db.commit()
        await db.refresh(size)
        return size
    except IntegrityError as error:
        await db.rollback()
        if _is_duplicate_size_name(error):
            raise SizeAlreadyExists(
                f"Size '{validated_data.name}' already exists."
            ) from error
        raise


async def update_size(
    db: AsyncSession,
    size_id: int,
    size_data: SizeUpdateSchema,
) -> Size:
    result = await db.execute(
        select(Size).where(Size.id == size_id).with_for_update()
    )
    size = result.scalar_one_or_none()
    if size is None or not size.is_active:
        raise SizeNotFound(f"Size with id {size_id} was not found.")

    if size_data.name is not None:
        size.name = size_data.name

    try:
        await db.commit()
        await db.refresh(size)
        return size
    except IntegrityError as error:
        await db.rollback()
        if _is_duplicate_size_name(error):
            raise SizeAlreadyExists(
                f"Size '{size_data.name}' already exists."
            ) from error
        raise


async def deactivate_size(db: AsyncSession, size_id: int) -> None:
    result = await db.execute(
        select(Size).where(Size.id == size_id).with_for_update()
    )
    size = result.scalar_one_or_none()
    if size is None:
        raise SizeNotFound(f"Size with id {size_id} was not found.")
    if not size.is_active:
        return

    size.is_active = False
    await db.commit()