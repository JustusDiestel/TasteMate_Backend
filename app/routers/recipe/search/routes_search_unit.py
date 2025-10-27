from typing import List

from fastapi import Query
from sqlmodel import select
from starlette.requests import Request

from app.database.models import SessionDep, UnitDB
from app.dependencies import limiter
from . import router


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
