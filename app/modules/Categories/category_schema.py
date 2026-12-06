from pydantic import BaseModel, ConfigDict, field_validator, model_validator


class CategorySchema(BaseModel):
    name: str
    description: str  | None

    @field_validator("description")
    @classmethod
    def description_has_at_most_100_words(cls, value: str | None) -> str | None:
        if value is not None and len(value.split()) > 100:
            raise ValueError("description must contain at most 100 words")
        return value


class CategoryUpdateSchema(BaseModel):
    name: str | None = None
    description: str | None = None

    @field_validator("name")
    @classmethod
    def name_cannot_be_null(cls, value: str | None) -> str:
        if value is None:
            raise ValueError("name cannot be null")
        if not value.strip():
            raise ValueError("name cannot be blank")
        return value

    @field_validator("description")
    @classmethod
    def description_has_at_most_100_words(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("description cannot be blank")
        if value is not None and len(value.split()) > 100:
            raise ValueError("description must contain at most 100 words")
        return value

    @model_validator(mode="after")
    def require_an_update_field(self) -> "CategoryUpdateSchema":
        if not self.model_fields_set:
            raise ValueError("at least one category field must be provided")
        return self


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None