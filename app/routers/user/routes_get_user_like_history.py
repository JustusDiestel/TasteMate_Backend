import enum

from fastapi import HTTPException
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from app.database.models import RecipeLikeDislikeDB, LikeStatus
from app.helpers.recipe_helper import LikeResponse
from . import router
from ...database.models import SessionDep
from ...dependencies import limiter
from ...helpers.auth_helpers import user_dep
from ...helpers.recipe_helper import LikeHistory


class LikeFilter(enum.Enum):
    LIKE = "like"
    DISLIKE = "dislike"
    ALL = "all"


@router.get(
    "/history",
    tags=["user"],
    summary="Get the users like/dislike history, by pages",
    description="Get the users like/dislike history, chronological by pages",
    response_model=LikeHistory,
)
@limiter.limit("60/minute")
async def get_user_like_history(
        user: user_dep,
        request: Request,
        session: SessionDep,
        page: int = 1,
        limit: int = 10,
        like_filter: LikeFilter = LikeFilter.ALL,
) -> LikeHistory:

    # calculate offest
    offset = (page - 1) * limit

    if like_filter == LikeFilter.ALL:
        user_history = session.exec(
            select(RecipeLikeDislikeDB)
            .where(RecipeLikeDislikeDB.user_id == user.id)
            .order_by(RecipeLikeDislikeDB.changed_at.desc())  # type: ignore[attr-defined]
            .offset(offset)
            .limit(limit)
        ).all()
    else:
        user_history = session.exec(
            select(RecipeLikeDislikeDB)
            .where(RecipeLikeDislikeDB.user_id == user.id)
            .where(
                RecipeLikeDislikeDB.like_status
                == (LikeStatus.LIKE if like_filter == LikeFilter.LIKE else LikeStatus.DISLIKE)
            )
            .order_by(RecipeLikeDislikeDB.changed_at.desc())  # type: ignore[attr-defined]
            .offset(offset)
            .limit(limit)
        ).all()

    while not user_history and page > 1:
        page -= 1
        offset = (page - 1) * limit

        user_history = session.exec(
            select(RecipeLikeDislikeDB)
            .where(RecipeLikeDislikeDB.user_id == user.id)
            .order_by(RecipeLikeDislikeDB.changed_at.desc())  # type: ignore[attr-defined]
            .offset(offset)
            .limit(limit)
        ).all()

    if not user_history:
        raise HTTPException(status_code=status.HTTP_204_NO_CONTENT)

    like_history = LikeHistory(LikeResponses=[])

    for entry in user_history:
        like_history.LikeResponses.append(
            LikeResponse(recipe_id=entry.recipe_id, liked=(entry.like_status == LikeStatus.LIKE), date=entry.changed_at)
        )

    return like_history
