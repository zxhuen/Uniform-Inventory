from app.models import (
    Course,
    FulfillmentStatus,
    Product,
    SalesOrder,
    Size,
    Student,
)


def test_catalog_and_student_models_match_course_schema():
    assert set(Course.__table__.columns.keys()) == {
        "id",
        "code",
        "name",
        "is_active",
        "created_at",
        "updated_at",
    }
    assert {
        "category_id",
        "course_id",
        "name",
        "description",
        "gender",
        "size_id",
        "unit_price",
        "is_active",
    }.issubset(Product.__table__.columns.keys())
    assert "course_id" in Student.__table__.columns
    assert "strand" not in Student.__table__.columns
    assert "product_variants" not in Course.metadata.tables


def test_sales_order_schema_uses_current_fulfillment_statuses_and_releases():
    assert {status.value for status in FulfillmentStatus} == {
        "awaiting_stock",
        "partially_released",
        "ready_for_pickup",
        "released",
    }
    assert SalesOrder.__table__.c.fulfillment_status.server_default.arg.text == (
        "'awaiting_stock'"
    )
    assert SalesOrder.releases.property.uselist


def test_category_is_active_defaults_to_true():
    from app.models import Category

    column = Category.__table__.c.is_active

    assert column.nullable is False
    assert column.default.arg is True
    assert column.server_default.arg.text == "true"


def test_course_is_active_defaults_to_true():
    column = Course.__table__.c.is_active

    assert column.nullable is False
    assert column.default.arg is True
    assert column.server_default.arg.text == "true"


def test_size_is_active_defaults_to_true():
    column = Size.__table__.c.is_active

    assert column.nullable is False
    assert column.default.arg is True
    assert column.server_default.arg.text == "true"
