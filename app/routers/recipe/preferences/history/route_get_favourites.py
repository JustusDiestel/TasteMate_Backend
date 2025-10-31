from typing import List

from sqlmodel import select
from app.database.models import RecipeDB, RecipeLikeDislikeDB, TagDB, RecipeTagLinkDB, PictureDB, SessionDep, LikeStatus
from app.helpers.auth_helpers import user_dep
from app.helpers.recipe_helper import RecipePreview

from . import router


@router.get(
    "/favourites",
    tags=["recipe"],
    summary=("Get all liked recipes with titel, pictures and tags"),
    description="Returns a list of all recipes liked by the current user, including title, preview image, "
                "tags, and a short description.",
    )
async def get_favorites(
        session: SessionDep,
        user: user_dep,
        limit: int = 20,       # wie viele pro Seite
        offset: int = 0        # ab welchem Eintrag
) -> List[RecipePreview]:
    stmt = (
        select(RecipeDB)
        .join(RecipeLikeDislikeDB)
        .where(
            RecipeLikeDislikeDB.user_id == user.id,
            RecipeLikeDislikeDB.like_status == LikeStatus.LIKE
        )
        .limit(limit)
        .offset(offset)
    )
    recipes = session.exec(stmt).all()

    # Vorschau bauen
    previews = []
    for recipe in recipes:
        # Tags abrufen
        tag_stmt = (
            select(TagDB.name)
            .join(RecipeTagLinkDB)
            .where(RecipeTagLinkDB.recipe_id == recipe.id)
        )
        tags = [t for t in session.exec(tag_stmt).all()]

        # Erstes Bild (falls vorhanden)
        picture_stmt = select(PictureDB.url).where(PictureDB.recipe_id == recipe.id)
        image_url = session.exec(picture_stmt).first()
        assert recipe.id is not None
        previews.append(
            RecipePreview(
                id=recipe.id,
                title=recipe.title,
                image_url=image_url,
                tags=tags,
                short_description=(recipe.description[:100] + "...") if recipe.description else None,
            )
        )

    return previews
