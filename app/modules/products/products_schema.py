from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator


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