from __future__ import annotations

import uuid
from decimal import Decimal, ROUND_HALF_UP
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.models import (
    Category,
    Course,
    Product,
    SalesOrder,
    SalesOrderItem,
    Size,
    Student,
    User,
)
from app.modules.sales.sales_schema import (
    SalesOrderCreateSchema,
    SalesOrderItemCreateSchema,
    SalesProductOptionsResponse,
    StudentForOrderSchema,
)


class SalesOrderValidationError(Exception):
    """Raised when request data or referenced records are invalid."""


class SalesOrderStudentCreateError(Exception):
    """Raised when a missing student cannot be created."""


class SalesOrderConflictError(Exception):
    """Raised when database constraints prevent order creation."""


async def list_sales_products(
    db: AsyncSession,
    gender: str | None = None,
    size_id: int | None = None,
    category_id: int | None = None,
    course_id: int | None = None,
) -> list[Product]:
    statement = (
        select(Product)
        .options(
            joinedload(Product.category),
            joinedload(Product.size),
        )
        .where(Product.is_active.is_(True))
    )

    if gender is not None:
        statement = statement.where(
            func.lower(Product.gender) == gender.strip().lower()
        )
    if size_id is not None:
        statement = statement.where(Product.size_id == size_id)
    if category_id is not None:
        statement = statement.where(Product.category_id == category_id)
    if course_id is not None:
        statement = statement.where(Product.course_id == course_id)

    statement = statement.order_by(Product.name, Product.id)
    result = await db.execute(statement)
    return list(result.unique().scalars().all())


async def list_sales_product_options(
    db: AsyncSession,
) -> SalesProductOptionsResponse:
    categories_result = await db.scalars(
        select(Category)
        .join(Product, Product.category_id == Category.id)
        .where(
            Category.is_active.is_(True),
            Product.is_active.is_(True),
        )
        .distinct()
        .order_by(Category.name, Category.id)
    )
    sizes_result = await db.scalars(
        select(Size)
        .join(Product, Product.size_id == Size.id)
        .where(
            Size.is_active.is_(True),
            Product.is_active.is_(True),
        )
        .distinct()
        .order_by(Size.name, Size.id)
    )
    courses_result = await db.scalars(
        select(Course)
        .join(Product, Product.course_id == Course.id)
        .where(
            Course.is_active.is_(True),
            Product.is_active.is_(True),
        )
        .distinct()
        .order_by(Course.name, Course.id)
    )
    genders_result = await db.scalars(
        select(Product.gender)
        .where(
            Product.is_active.is_(True),
            Product.gender.is_not(None),
        )
        .distinct()
        .order_by(Product.gender)
    )

    return SalesProductOptionsResponse(
        categories=list(categories_result.all()),
        sizes=list(sizes_result.all()),
        courses=list(courses_result.all()),
        genders=list(genders_result.all()),
    )


async def list_sales_orders(db: AsyncSession) -> list[SalesOrder]:
    statement = (
        select(SalesOrder)
        .options(
            selectinload(SalesOrder.items),
            joinedload(SalesOrder.student),
            joinedload(SalesOrder.creator),
        )
        .order_by(SalesOrder.created_at.desc(), SalesOrder.id)
    )
    result = await db.execute(statement)
    return list(result.unique().scalars().all())


async def _find_student(db: AsyncSession, student_id: int) -> Student | None:
    return await db.get(Student, student_id)


async def _create_student(
    db: AsyncSession,
    student_id: int,
    payload: StudentForOrderSchema,
) -> Student:
    course = await db.get(Course, payload.course_id)
    if course is None:
        raise SalesOrderStudentCreateError(
            f"Course with id {payload.course_id} was not found."
        )

    student = Student(
        student_id=student_id,
        course_id=payload.course_id,
        last_name=payload.last_name,
        first_name=payload.first_name,
        middle_initial=payload.middle_initial,
    )
    db.add(student)
    try:
        await db.flush()
    except IntegrityError as exc:
        await db.rollback()
        raise SalesOrderStudentCreateError(
            f"Unable to create student with id {student_id}."
        ) from exc
    except SQLAlchemyError as exc:
        await db.rollback()
        raise SalesOrderStudentCreateError(
            f"Unable to create student with id {student_id}."
        ) from exc
    return student


async def _resolve_student(db: AsyncSession, schema: SalesOrderCreateSchema) -> Student:
    # If the student exists, use that record. Otherwise, create it from the
    # embedded student data so the order can still be placed.
    student = await _find_student(db, schema.student_id)
    if student is not None:
        return student

    if schema.student is None:
        raise SalesOrderValidationError(
            "Student not found. Provide 'student' data to create a new student."
        )

    return await _create_student(db, schema.student_id, schema.student)


def _validate_items(items: Sequence[SalesOrderItemCreateSchema]) -> list[int]:
    if not items:
        raise SalesOrderValidationError("At least one item is required.")

    # planning to change set to list since there are just a few items but idk, maybe we can just keep it as set for now since it's way more faster if I got like 200 items or something
    product_ids: list[int] = []
    seen: set[int] = set()
    for item in items:
        if item.product_id in seen:
            raise SalesOrderValidationError(
                f"Duplicate product_id in items: {item.product_id}."
            )
        seen.add(item.product_id)
        product_ids.append(item.product_id)
    return product_ids


async def _load_products(db: AsyncSession, product_ids: list[int]) -> dict[int, Product]:
    statement = (
        select(Product)
        .where(Product.id.in_(product_ids))
        .options(selectinload(Product.course), selectinload(Product.size))
    )
    result = await db.execute(statement)
    products = {product.id: product for product in result.scalars().all()}

    missing = [product_id for product_id in product_ids if product_id not in products]
    if missing:
        raise SalesOrderValidationError(
            "Invalid product reference(s): "
            + ", ".join(str(product_id) for product_id in missing)
            + "."
        )

    inactive = [
        product.id for product in products.values() if not product.is_active
    ]
    if inactive:
        raise SalesOrderValidationError(
            "Inactive product reference(s): "
            + ", ".join(str(product_id) for product_id in inactive)
            + "."
        )

    return products


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _build_order_item(
    order_id,
    item: SalesOrderItemCreateSchema,
    product: Product,
    amount: Decimal,
) -> SalesOrderItem:
    unit_price = _money(Decimal(str(product.unit_price)))
    return SalesOrderItem(
        sales_order_id=order_id,
        product_id=product.id,
        product_name_snapshot=product.name,
        sku_snapshot=None,
        course_snapshot=product.course.name if product.course is not None else None,
        gender_snapshot=product.gender,
        size_snapshot=product.size.name if product.size is not None else None,
        color_snapshot=None,
        unit_price_snapshot=unit_price,
        quantity=item.quantity,
        amount=amount,
    )


def _calculate_amounts(
    items: Sequence[SalesOrderItemCreateSchema],
    products: dict[int, Product],
) -> tuple[list[SalesOrderItem], Decimal]:
    order_items: list[SalesOrderItem] = []
    total = Decimal("0.00")

    for item in items:
        product = products[item.product_id]
        unit_price = _money(Decimal(str(product.unit_price)))
        amount = _money(unit_price * item.quantity)
        total += amount
        order_items.append(_build_order_item(order_id=None, item=item, product=product, amount=amount))

    return order_items, _money(total)


async def create_sales_order(
    db: AsyncSession,
    schema: SalesOrderCreateSchema,
    current_user: User,
) -> SalesOrder:
    # Validate request before starting writes.
    product_ids = _validate_items(schema.items)

    # Student lookup/create happens here. Existing records are reused; missing
    # students are created from the request payload.
    student = await _resolve_student(db, schema)

    products = await _load_products(db, product_ids)
    order_items, total_amount = _calculate_amounts(schema.items, products)

    order = SalesOrder(
        student_id=student.student_id,
        created_by=current_user.id,
        reference_number=str(uuid.uuid4()),
        total_amount=total_amount,
    )

    try:
        db.add(order)
        await db.flush()

        for item in order_items:
            item.sales_order_id = order.id
            db.add(item)

        await db.commit()
        await db.refresh(order, attribute_names=["items"])
    except IntegrityError as exc:
        await db.rollback()
        raise SalesOrderConflictError("Conflict while creating sales order.") from exc
    except SQLAlchemyError:
        await db.rollback()
        raise

    return order