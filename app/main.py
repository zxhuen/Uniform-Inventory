from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.database import engine
from app.core.limiter import limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from fastapi.middleware.cors import CORSMiddleware
from app.modules.login.login_api import router as login_router
from app.modules.dashboard.dashboard_api import router as dashboard_router
from app.modules.Categories.category_api import router as category_router
from app.modules.courses.courses_api import router as courses_router
from app.modules.inventory.inventory_api import router as inventory_router
from app.modules.orders.orders_api import router as orders_router
from app.modules.inventory_movements.inventory_movements_api import (
    router as inventory_movements_router,
)
from app.modules.products.products_api import router as products_router
from app.modules.sales.sales_api import router as sales_router
from app.modules.size.size_api import router as size_router
from app.modules.stock_orders.stock_orders_api import router as stock_orders_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title="Uniform Inventory API", lifespan=lifespan)

app.state.limiter = limiter

app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler
)

app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://localhost:3000",

    ],
    allow_credentials=True,
    allow_methods=["*"],  # Allows GET, POST, OPTIONS, etc.
    allow_headers=["*"],  # Allows all headers
)

app.include_router(login_router)
app.include_router(dashboard_router)
app.include_router(category_router)
app.include_router(courses_router)
app.include_router(inventory_router)
app.include_router(orders_router)
app.include_router(inventory_movements_router)
app.include_router(products_router)
app.include_router(sales_router)
app.include_router(size_router)
app.include_router(stock_orders_router)
