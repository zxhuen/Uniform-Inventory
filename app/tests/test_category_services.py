import asyncio

import pytest
from pydantic import ValidationError

from app.modules.Categories.category_services import (
    CategoryAlreadyExists,
    add_category,
    get_categories,
)


def test_add_category_persists_category(create_test_database):
    async def create_category():
        async with create_test_database() as db:
            category = await add_category(
                db,
                name="Repository test category",
                description="A category created by the repository test.",
            )
            assert category.id is not None
            assert category.name == "Repository test category"
            assert category.description == "A category created by the repository test."

    asyncio.run(create_category())


def test_add_category_rejects_duplicate_name(create_test_database):
    async def create_duplicate():
        async with create_test_database() as db:
            await add_category(db, name="Duplicate test category", description="First.")
            with pytest.raises(CategoryAlreadyExists):
                await add_category(
                    db,
                    name="Duplicate test category",
                    description="Second.",
                )

    asyncio.run(create_duplicate())


def test_get_categories_returns_persisted_categories(create_test_database):
    async def retrieve_categories():
        async with create_test_database() as db:
            expected = await add_category(
                db,
                name="Listed repository category",
                description="A category retrieved by the repository test.",
            )

            categories = await get_categories(db)

            assert any(category.id == expected.id for category in categories)

    asyncio.run(retrieve_categories())


def test_add_category_validates_description_before_database_write(
    create_test_database,
):
    async def create_invalid_category():
        async with create_test_database() as db:
            with pytest.raises(ValidationError):
                await add_category(
                    db,
                    name="Invalid test category",
                    description=" ".join(["word"] * 101),
                )

    asyncio.run(create_invalid_category())
