from sqlalchemy import delete, Integer
from sqlalchemy.sql.expression import cast
from starlette.requests import Request

from app.database.models import SessionDep, RecipeLikeDislikeDB
from app.dependencies import limiter
from app.helpers.auth_helpers import user_dep
from app.helpers.general_helpers import SimpleMessage
from . import router


@router.delete("/clear",
               tags=["history"],
               summary="Clear Like/Dislike History",
               description=(
                       "Clear the user's entire like/dislike history for recipes."
               )
               )
@limiter.limit("1/minute")
async def clear_like_dislike_history(
        request: Request,
        session: SessionDep,
        user: user_dep,
) -> SimpleMessage:
    session.exec(
        delete(RecipeLikeDislikeDB).where(
            cast(RecipeLikeDislikeDB.user_id, Integer) == user.id
        )
    )
    session.commit()
    return SimpleMessage(message="Like/Dislike history cleared")
