from fastapi import HTTPException
from sqlmodel import select, Session, func
from starlette import status

from app.database.models import RecipeDB, SessionDep, RecipeLikeDislikeDB, LikeStatus
from app.helpers.auth_helpers import user_dep
from app.helpers.recipe_helper import RecipeDetail, IngredientCreate, StepCreate, TagCreate, PictureIdResponse
from . import router


@router.get(
    "/info/{recipe_id}",
    tags=["recipe"],
    summary="Get Info for a specific Recipe",
    description="Returns a detailed recipe including tags, ingredients etc",
    response_model=RecipeDetail,
)
async def get_recipe_by_id(
    recipe_id: int,
    session: SessionDep,
    user: user_dep,
) -> RecipeDetail:
    return build_recipe_detail(session, recipe_id)


def get_like_count(session: Session, recipe_id: int) -> int:
    stmt = (
        select(func.count())
        .select_from(RecipeLikeDislikeDB)
        .where(RecipeLikeDislikeDB.recipe_id == recipe_id, RecipeLikeDislikeDB.like_status == LikeStatus.LIKE)
    )
    result = session.exec(stmt).one()
    return result or 0


def build_recipe_detail(session: Session, recipe_id: int) -> RecipeDetail:
    recipe = session.exec(select(RecipeDB).where(RecipeDB.id == recipe_id)).first()
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    ingredients = [
        IngredientCreate(
            name=i.name.name,
            unit=i.unit.name if i.unit else None,
            amount=i.amount,
        )
        for i in recipe.ingredients
    ]

    steps = [
        StepCreate(
            number=s.number,
            description=s.description,
            time_minutes=s.time_minutes,
        )
        for s in recipe.steps
    ]

    tags = [
        TagCreate(
            name=t.name,
        )
        for t in recipe.tags
    ]

    images = [
        PictureIdResponse(
            picture_id=pic.id if pic.id else -1,
        )
        for pic in recipe.pictures
    ]

    assert recipe.id is not None
    like_count = get_like_count(session, recipe.id)

    return RecipeDetail(
        id=recipe.id,
        title=recipe.title,
        description=recipe.description,
        tags=tags,
        created_at=str(recipe.created_at) if recipe.created_at else None,
        ingredients=ingredients,
        steps=steps,
        likes=like_count,
        images=images,
    )
