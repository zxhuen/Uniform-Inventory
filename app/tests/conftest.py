import asyncio

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.main import app
from app.core.database import Base, get_db

from app.models import User

@pytest.fixture(scope="session", autouse=True)
def create_test_database(tmp_path_factory):
    database_path = tmp_path_factory.mktemp("database") / "test.sqlite"
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{database_path}",
        poolclass=NullPool,
    )
    testing_session_local = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async def create_tables():
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    asyncio.run(create_tables())
    yield testing_session_local

    async def drop_tables():
        async with test_engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await test_engine.dispose()

    asyncio.run(drop_tables())


@pytest.fixture(autouse=True)
def cleanup(create_test_database):
    yield

    async def clear_users():
        async with create_test_database() as db:
            await db.execute(delete(User))
            await db.commit()

    asyncio.run(clear_users())


@pytest.fixture
def client(create_test_database):
    async def override_get_db():
        async with create_test_database() as db:
            yield db


    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client:
        yield client

    app.dependency_overrides.clear()