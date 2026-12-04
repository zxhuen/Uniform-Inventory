from pydantic import BaseModel, ConfigDict, field_validator


class CategorySchema(BaseModel):
    name: str
    description: str  | None

    @field_validator("description")
    @classmethod
    def description_has_at_most_100_words(cls, value: str) -> str:
        if len(value.split()) > 100:
            raise ValueError("description must contain at most 100 words")
        return value


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None