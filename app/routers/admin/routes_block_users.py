from fastapi import HTTPException
from starlette import status

from . import router
from ...database.models import UserDB, RecipeDB, SessionDep, BannedEmail
from sqlmodel import select

from ...helpers.admin_helpers import BlockedUserInformation
from ...helpers.auth_helpers import admin_dep


@router.post(
    "/users/{user_id}/ban",
    tags=["admin"],
    summary="Block user and rewrite the recipes owner to a fictional one",
    description="Deletes the user and gives all recipes to a local one to keep all recipes  "
                "email is not allowed to be used for a new account",
)
async def ban_user(
    user_id: int,
    session: SessionDep,
    admin_user: admin_dep,
) -> BlockedUserInformation:
    user = session.exec(select(UserDB).where(UserDB.user_id == user_id)).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    # Strohmann-User holen
    placeholder_user = session.exec(
        select(UserDB).where(UserDB.email == "deleted@system.local")
    ).first()

    if not placeholder_user:
        placeholder_user = UserDB(
            email="deleted@system.local",
            name="Deleted User",
            password="!",
            role="admin",
        )
        session.add(placeholder_user)
        session.commit()
        session.refresh(placeholder_user)

    # Rezepte auf Strohmann übertragen
    recipes = session.exec(select(RecipeDB).where(RecipeDB.user_id == user_id)).all()
    assert placeholder_user.user_id is not None
    for recipe in recipes:
        recipe.user_id = placeholder_user.user_id
        session.add(recipe)

    # Email zur Blacklist hinzufügen
    banned_email = BannedEmail(email=user.email)
    session.add(banned_email)

    # User löschen
    session.delete(user)
    session.commit()

    return BlockedUserInformation(
        deleted_user_id=user_id,
        transferred_recipes=len(recipes),
        banned_email=banned_email.email,
        to_user_id=placeholder_user.user_id,
    )
