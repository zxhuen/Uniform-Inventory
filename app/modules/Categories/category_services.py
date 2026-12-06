from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Category
from app.modules.Categories.category_schema import (
    CategorySchema,
    CategoryUpdateSchema,
)
from app.modules.Categories.category_respository import (
    get_categories_from_repository,
)


class CategoryAlreadyExists(Exception):
    pass


class CategoryNotFound(Exception):
    pass


def _is_duplicate_category_name(error: IntegrityError) -> bool:
    if (
        getattr(error.orig, "sqlstate", None) == "23505"
        and getattr(error.orig, "constraint_name", None) == "uq_categories_name"
    ):
        return True

    return str(error.orig) == "UNIQUE constraint failed: categories.name"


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

        if _is_duplicate_category_name(error):
            raise CategoryAlreadyExists(
                f"Category '{validated_data.name}' already exists."
            ) from error

        raise

    return category


async def update_category(
    db: AsyncSession,
    category_id: int,
    category_data: CategoryUpdateSchema,
) -> Category:
    try:
        category = await db.get(
            Category,
            category_id,
            with_for_update=True,
        )
        if category is None:
            raise CategoryNotFound(
                f"Category with id {category_id} was not found."
            )

        if category_data.name is not None:
            category.name = category_data.name
        if "description" in category_data.model_fields_set:
            category.description = category_data.description

        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        if _is_duplicate_category_name(error):
            raise CategoryAlreadyExists(
                f"Category '{category_data.name}' already exists."
            ) from error
        raise

    return category


async def deactivate_category(db: AsyncSession, category_id: int) -> None:
    category = await db.get(
        Category,
        category_id,
        with_for_update=True,
    )
    if category is None:
        raise CategoryNotFound(
            f"Category with id {category_id} was not found."
        )

    if not category.is_active:
        return

    category.is_active = False
    await db.commit()