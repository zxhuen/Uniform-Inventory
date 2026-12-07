from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class SizeCreateSchema(BaseModel):
    name: str = Field(min_length=1, max_length=10)

    @field_validator("name")
    @classmethod
    def name_cannot_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value


class SizeUpdateSchema(BaseModel):
    name: str | None = Field(default=None, max_length=10)

    @field_validator("name")
    @classmethod
    def name_cannot_be_null_or_blank(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("name cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("name cannot be blank")
        return value

    @model_validator(mode="after")
    def require_an_update_field(self) -> "SizeUpdateSchema":
        if not self.model_fields_set:
            raise ValueError("at least one size field must be provided")
        return self


class SizeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_active: bool