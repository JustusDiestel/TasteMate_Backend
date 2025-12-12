from datetime import datetime
from typing import List, Optional, Annotated

from annotated_types import Ge, Le, Gt
from fastapi import Query
from pydantic import (
    BaseModel,
    StringConstraints,
    Field,
    field_validator,
)


# --- Submodels ---
class StepCreate(BaseModel):
    number: Annotated[int, Ge(1), Le(50)]
    description: Annotated[str, StringConstraints(min_length=1, max_length=2500)]
    time_minutes: Optional[Annotated[int, Ge(0)]] = Field(default=None, description="Optional time in minutes")


class IngredientCreate(BaseModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    unit: Optional[Annotated[str, StringConstraints(min_length=1, max_length=50)]] = None
    amount: Annotated[float, Gt(0)]


class TagCreate(BaseModel):
    name: Annotated[str, StringConstraints(min_length=1, max_length=100)]


# --- Main Recipe Model ---
class RecipeCreate(BaseModel):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200)]
    description: Optional[Annotated[str, StringConstraints(max_length=5000)]] = None
    steps: List[StepCreate]
    ingredients: List[IngredientCreate]
    tags: Optional[List[TagCreate]] = None

    # --- Validators ---
    @classmethod
    @field_validator("steps")
    def validate_steps(cls, v: List[StepCreate]) -> List[StepCreate]:
        if not v:
            raise ValueError("At least one step is required.")
        if len(v) > 50:
            raise ValueError("A recipe can have at most 50 steps.")
        return v

    @classmethod
    @field_validator("ingredients")
    def validate_ingredients(cls, v: List[IngredientCreate]) -> List[IngredientCreate]:
        if not v:
            raise ValueError("At least one ingredient is required.")
        return v


class RecipeIdResponse(BaseModel):
    recipe_id: int


class PictureIdResponse(BaseModel):
    picture_id: int


class RecipeDetail(BaseModel):
    id: Optional[int] = None
    title: str
    description: Optional[str] = None
    created_at: Optional[str] = None
    steps: List[StepCreate]
    ingredients: List[IngredientCreate]
    tags: Optional[List[TagCreate]] = None
    likes: int
    images: List[PictureIdResponse]


class FavoriteRecipePreview(BaseModel):
    id: int
    title: str
    image_url: str | None
    tags: list[str]


class RecipePreview(BaseModel):
    id: int
    title: str
    image_url: str | None = None
    tags: list[str]
    short_description: str | None = None


class LikeResponse(BaseModel):
    recipe_id: int
    liked: bool
    date: datetime


class LikeHistory(BaseModel):
    LikeResponses: List[LikeResponse]


class RecipeSearchRequest(BaseModel):
    keywords: Annotated[str | None, Query()] = None
    tags: Annotated[List[str] | None, Query()] = None
    ingredients: Annotated[List[str] | None, Query()] = None
    total_Likes: Annotated[int | None, Query()] = None


class LikeFeed(BaseModel):
    LikeFeed: List[int]
