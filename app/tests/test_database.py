import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


def test_async_database_session(create_test_database):
    async def verify_session():
        async with create_test_database() as session:
            assert isinstance(session, AsyncSession)
            result = await session.execute(select(User))
            assert result.scalars().all() == []

    asyncio.run(verify_session())
