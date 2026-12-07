from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class CourseCreateSchema(BaseModel):
    code: str = Field(max_length=50)
    name: str = Field(max_length=150)

    @field_validator("code", "name")
    @classmethod
    def values_cannot_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be blank")
        return value


class CourseUpdateSchema(BaseModel):
    code: str | None = Field(default=None, max_length=50)
    name: str | None = Field(default=None, max_length=150)

    @field_validator("code", "name")
    @classmethod
    def values_cannot_be_null_or_blank(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("value cannot be null")
        value = value.strip()
        if not value:
            raise ValueError("value cannot be blank")
        return value

    @model_validator(mode="after")
    def require_an_update_field(self) -> "CourseUpdateSchema":
        if not self.model_fields_set:
            raise ValueError("at least one course field must be provided")
        return self


class CourseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    is_active: bool