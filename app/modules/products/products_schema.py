from datetime import datetime
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.modules.Categories.category_schema import CategoryResponse
from app.modules.courses.courses_schema import CourseResponse
from app.modules.size.size_schema import SizeResponse


class ProductCreateSchema(BaseModel):
    category_id: int = Field(gt=0)
    course_id: int | None = Field(default=None, gt=0)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    gender: str | None = Field(default=None, max_length=20)
    size_id: int | None = Field(default=None, gt=0)
    unit_price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    @field_validator("name")
    @classmethod
    def name_cannot_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @field_validator("gender")
    @classmethod
    def gender_cannot_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("gender cannot be blank")
        return value


class ProductUpdateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category_id: int | None = Field(default=None, gt=0)
    course_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, max_length=150)
    description: str | None = None
    gender: str | None = Field(default=None, max_length=20)
    size_id: int | None = Field(default=None, gt=0)
    unit_price: Decimal | None = Field(
        default=None,
        ge=0,
        max_digits=10,
        decimal_places=2,
    )

    @field_validator("category_id", "name", "unit_price")
    @classmethod
    def required_values_cannot_be_null(
        cls,
        value: int | str | Decimal | None,
    ) -> int | str | Decimal:
        if value is None:
            raise ValueError("this field cannot be null")
        return value

    @field_validator("name")
    @classmethod
    def name_cannot_be_blank(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @field_validator("gender")
    @classmethod
    def gender_cannot_be_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("gender cannot be blank")
        return value

    @model_validator(mode="after")
    def require_an_update_field(self) -> "ProductUpdateSchema":
        if not self.model_fields_set:
            raise ValueError("at least one product field must be provided")
        return self


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    course_id: int | None
    name: str
    description: str | None
    gender: str | None
    size_id: int | None
    unit_price: Decimal
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductFormOptionsResponse(BaseModel):
    categories: list[CategoryResponse]
    sizes: list[SizeResponse]
    courses: list[CourseResponse]


class ProductPriceHistoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    price: Decimal
    effective_from: datetime
    effective_until: datetime | None
    created_at: datetime