from typing import List

from fastapi import Query
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from app.database.models import SessionDep, IngredientNameDB
from app.dependencies import limiter
from . import router


@router.get(
    "/ingredients",
    tags=["search"],
    summary="Search for ingredient names",
    description="Search ingredient names for frontend autocomplete. Matches partially and is case-insensitive.",
    response_model=List[str],
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Invalid query parameters",
        },
    },
)
@limiter.limit("60/minute")
async def get_ingredients(
    session: SessionDep,
    request: Request,
    q: str = Query(..., min_length=1, max_length=100, description="Partial ingredient name to search"),
) -> List[str]:
    stmt = (
        select(IngredientNameDB.name)
        .where(IngredientNameDB.name.ilike(f"%{q}%"))  # type: ignore[attr-defined]
        .limit(20)  # type: ignore[attr-defined]
    )  # type: ignore[attr-defined]
    results = session.execute(stmt)
    return [row[0] for row in results.fetchall()]
