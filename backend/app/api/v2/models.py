from typing import Any, Literal

from pydantic import BaseModel, model_validator, Field, ConfigDict, field_validator

from ..api_models import coerce_img_base64


class BaseAPIModel(BaseModel):
    pass


class RecognizeInput(BaseAPIModel):
    text: str | None = None
    img_base64: bytes | None = None

    @field_validator("img_base64", mode="before")
    @classmethod
    def _coerce_img_base64(cls, value: Any) -> Any:
        return coerce_img_base64(value)

    @model_validator(mode='after')
    def check_only_one_not_null(self) -> 'RecognizeInput':
        not_none_count = sum(
            field is not None for field in (self.text, self.img_base64)
        )

        if not_none_count == 0:
            raise ValueError(
                'Не передано ни text, ни img_base64')
        if not_none_count > 1:
            raise ValueError(
                "Можно передать только одно из: text или img_base64"
            )

        return self


class ProductInput(BaseAPIModel):
    name: str
    quantity: float | None = None
    unit: Literal["шт", "кг", "г", "л", "мл"] | None = None


class Product(ProductInput):
    source: Literal["photo", "text", "merged"] | None = None
    added_at: float | None = None


class RecognizeResult(BaseAPIModel):
    model_config = ConfigDict(extra="ignore")
    products: list[Product]
    confidence: float = Field(default=0.0, ge=0, le=1.0)
    mode: Literal["single", "accumulate"] = "single"
    duplicates_merged: int = 0


class RecipesInput(BaseAPIModel):
    products: list[ProductInput]


class RecipeInput(BaseAPIModel):
    title: str
    steps: list[str]


class RecipesResult(BaseAPIModel):
    recipes: list[RecipeInput] = Field(default_factory=list)


class Ingredient(BaseAPIModel):
    name: str
    quantity: int | None = None
    unit: Literal["шт", "г", "мл"] | None = None
    quantity_estimated: bool
    added_base: bool
    substitute: str | None = None


class Step(BaseAPIModel):
    order: int
    text: str
    duration_min: int


class RecipeInputV2(BaseAPIModel):
    title: str
    servings: int
    difficulty: Literal["легко", "средне"]
    cooking_method: str
    oven_temp_c: int | None = None
    doneness: str
    cooling: str | None = None
    time_total_min: int
    time_active_min: int
    ingredients: list[Ingredient] = Field(default_factory=list)
    steps: list[Step]
    warning: str | None = None


class FullRecipesResult(BaseAPIModel):
    persons: int
    persons_assumed: bool
    recipes: list[RecipeInputV2]
    warning: str | None = None
