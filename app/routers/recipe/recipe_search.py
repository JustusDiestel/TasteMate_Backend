from typing import List

from fastapi import APIRouter, Query
from sqlmodel import select
from starlette import status
from starlette.requests import Request

from app.database.models import SessionDep, IngredientNameDB, UnitDB, TagDB
from app.dependencies import limiter

router = APIRouter(prefix="/recipes/search")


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
    stmt = (select(IngredientNameDB.name)
            .where(IngredientNameDB.name.ilike(f"%{q}%")).limit(20))  # type: ignore[attr-defined]
    results = session.execute(stmt)
    return [row[0] for row in results.fetchall()]


@router.get(
    "/units",
    tags=["search"],
    summary="Search for measurement units",
    description="Search for measurement units for frontend autocomplete. Matches partially and is case-insensitive.",
    response_model=List[str],
)
@limiter.limit("60/minute")
async def get_units(
        session: SessionDep,
        request: Request,
        q: str = Query(..., min_length=1, max_length=50, description="Partial unit name to search"),
) -> List[str]:
    stmt = select(UnitDB.name).where(UnitDB.name.ilike(f"%{q}%")).limit(20)  # type: ignore[attr-defined]
    results = session.execute(stmt)
    return [row[0] for row in results.fetchall()]


@router.get(
    "/tags",
    tags=["search"],
    summary="Search for recipe tags",
    description="Search for recipe tags for frontend autocomplete. Matches partially and is case-insensitive.",
    response_model=List[str],
    responses={
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Invalid query parameters",
        },
    },
)
@limiter.limit("60/minute")
async def get_tags(
        session: SessionDep,
        request: Request,
        q: str = Query(..., min_length=1, max_length=100, description="Partial tag name to search"),
) -> List[str]:
    stmt = select(TagDB.name).where(TagDB.name.ilike(f"%{q}%")).limit(20)  # type: ignore[attr-defined]
    results = session.execute(stmt)
    return [row[0] for row in results.fetchall()]
