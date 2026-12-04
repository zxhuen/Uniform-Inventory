from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

database_url = make_url(settings.DATABASE_URL)
if database_url.get_backend_name() == "postgresql":
    database_url = database_url.set(drivername="postgresql+asyncpg")

ASYNC_DATABASE_URL = database_url.render_as_string(hide_password=False)

connect_args = {}
if database_url.get_backend_name() == "postgresql":
    connect_args["statement_cache_size"] = 0

engine = create_async_engine(
    ASYNC_DATABASE_URL,
    echo=True,
    pool_pre_ping=True,
    connect_args={
        "statement_cache_size": 0,
    },
)

SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with SessionLocal() as db:
        yield db