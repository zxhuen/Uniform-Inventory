from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category
from app.modules.Categories.category_schema import CategorySchema
from app.modules.Categories.category_respository import (
    get_categories_from_repository
)


class CategoryAlreadyExists(Exception):
    pass


async def get_categories(db: AsyncSession) -> list[Category]:
    return await get_categories_from_repository(db)


async def add_category(
    db: AsyncSession, name: str, description: str
) -> Category:
    validated_data = CategorySchema(
        name=name,
        description=description,
    )

    category = Category(
        name=validated_data.name,
        description=validated_data.description,
    )

    try:
        db.add(category)
        await db.commit()
        await db.refresh(category)

    except IntegrityError as error:
        await db.rollback()

        if getattr(error.orig, "sqlstate", None) == "23505":
            if getattr(error.orig, "constraint_name", None) == "uq_categories_name":
                raise CategoryAlreadyExists(
                    f"Category '{validated_data.name}' already exists."
                ) from error

        raise

    return category