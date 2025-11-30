from datetime import datetime, timezone
from enum import Enum
from typing import Annotated, Generator, Any, Optional, List

from fastapi import Depends
from sqlalchemy import UniqueConstraint
from sqlmodel import SQLModel, Session, create_engine, Field, Relationship

from app.dependencies import DATABASE_URL


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"


class LikeStatus(str, Enum):
    LIKE = "like"
    DISLIKE = "dislike"


#######################################################################
########################### DB Models here ############################
#######################################################################

############################# User Model ##############################


class UserDB(SQLModel, table=True):
    __tablename__ = "USER"
    user_id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, nullable=False)
    name: str = Field(unique=True, nullable=False)
    password: str = Field(nullable=False)
    role: UserRole = Field(default=UserRole.USER, nullable=False)


############################ Recipe Model #############################


# --- Link tables ---
class RecipeTagLinkDB(SQLModel, table=True):
    recipe_id: int = Field(foreign_key="recipe.id", primary_key=True, ondelete="CASCADE")
    tag_id: int = Field(foreign_key="tag.id", primary_key=True, ondelete="CASCADE")


# --- Reusable entities ---
class UnitDB(SQLModel, table=True):
    __tablename__ = "unit"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=50, unique=True)

    ingredients: List["IngredientDB"] = Relationship(back_populates="unit")


class IngredientNameDB(SQLModel, table=True):
    __tablename__ = "ingredientname"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, unique=True)

    ingredients: List["IngredientDB"] = Relationship(back_populates="name")


class TagDB(SQLModel, table=True):
    __tablename__ = "tag"
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(max_length=100, unique=True)

    recipes: List["RecipeDB"] = Relationship(back_populates="tags", link_model=RecipeTagLinkDB)


# --- Core models ---
class RecipeDB(SQLModel, table=True):
    __tablename__ = "recipe"
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str = Field(max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)

    user_id: int = Field(foreign_key="USER.user_id", nullable=False, ondelete="CASCADE")

    created_at: datetime = Field(default=datetime.now(timezone.utc))

    steps: List["StepDB"] = Relationship(back_populates="recipe")
    ingredients: List["IngredientDB"] = Relationship(back_populates="recipe")
    pictures: List["PictureDB"] = Relationship(back_populates="recipe")
    tags: List[TagDB] = Relationship(back_populates="recipes", link_model=RecipeTagLinkDB)


class StepDB(SQLModel, table=True):
    __tablename__ = "step"
    id: Optional[int] = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipe.id", ondelete="CASCADE")
    number: int = Field(ge=1, le=50)
    description: str = Field(max_length=2500)
    time_minutes: Optional[int] = Field(default=None, ge=0)

    recipe: RecipeDB = Relationship(back_populates="steps")


class IngredientDB(SQLModel, table=True):
    __tablename__ = "ingredient"
    id: Optional[int] = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipe.id", ondelete="CASCADE")
    name_id: int = Field(foreign_key="ingredientname.id", ondelete="CASCADE")
    unit_id: Optional[int] = Field(foreign_key="unit.id", ondelete="CASCADE")
    amount: float

    recipe: RecipeDB = Relationship(back_populates="ingredients")
    name: IngredientNameDB = Relationship(back_populates="ingredients")
    unit: Optional[UnitDB] = Relationship(back_populates="ingredients")


class PictureDB(SQLModel, table=True):
    __tablename__ = "picture"
    id: Optional[int] = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipe.id", ondelete="CASCADE")
    url: str = Field(max_length=250)

    recipe: RecipeDB = Relationship(back_populates="pictures")


######################### Like/Dislike Model ##########################


class RecipeLikeDislikeDB(SQLModel, table=True):
    __tablename__ = "recipelikedislike"
    __table_args__ = (UniqueConstraint("recipe_id", "user_id", name="unique_user_recipe_like"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    recipe_id: int = Field(foreign_key="recipe.id", nullable=False)
    user_id: int = Field(foreign_key="USER.user_id", nullable=False)
    changed_at: datetime = Field(default=datetime.now(timezone.utc), nullable=False)
    like_status: LikeStatus = Field(default=LikeStatus.LIKE, nullable=False)


#######################################################################
############################## Helper #################################
#######################################################################


def create_all_tables() -> None:
    SQLModel.metadata.create_all(engine)


engine = create_engine(DATABASE_URL)


def get_session() -> Generator[Session, Any, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


class BannedEmail(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
