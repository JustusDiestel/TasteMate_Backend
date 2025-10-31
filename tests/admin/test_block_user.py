from sqlmodel import select
from starlette import status
from werkzeug.security import generate_password_hash
from app.database.models import UserDB, RecipeDB, BannedEmail


def test_ban_user_deletes_and_transfers(client, session):
    """Testet, dass ein User gelöscht, seine Rezepte übertragen und seine E-Mail gesperrt wird."""

    # --- Strohmann-User sicherstellen ---
    placeholder = session.exec(
        select(UserDB).where(UserDB.email == "deleted@system.local")
    ).first()
    if not placeholder:
        placeholder = UserDB(
            email="deleted@system.local",
            name="Deleted User",
            password="!",
            role="user",
        )
        session.add(placeholder)
        session.commit()
        session.refresh(placeholder)

    # --- Test-User und Rezept anlegen ---
    user = UserDB(
        email="bantest@example.com",
        name="banuser",
        password=generate_password_hash("secret"),
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    recipe = RecipeDB(title="Ban Test Recipe", user_id=user.user_id)
    session.add(recipe)
    session.commit()
    session.refresh(recipe)

    # --- Admin anlegen und einloggen ---
    admin = UserDB(
        email="admin@example.com",
        name="admin",
        password=generate_password_hash("adminpw"),
        role="admin",
    )
    session.add(admin)
    session.commit()
    session.refresh(admin)

    # Login als Admin (API nutzt username, nicht email)
    login_resp = client.post(
        "/auth/login", data={"username": "admin", "password": "adminpw"}
    )
    assert login_resp.status_code == status.HTTP_200_OK, login_resp.text
    token = login_resp.json()["access_token"]

    # --- User bannen ---
    resp = client.post(
        f"/admin/users/{user.user_id}/ban",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == status.HTTP_200_OK, resp.text
    data = resp.json()

    # --- Prüfen, ob der User gelöscht wurde ---
    user_id = user.user_id  # direkt nach dem Refresh speichern
    session.expire_all()
    assert session.get(UserDB, user_id) is None

    # --- Prüfen, ob Rezept übertragen wurde ---
    transferred_recipe = session.get(RecipeDB, recipe.id)
    assert transferred_recipe.user_id == placeholder.user_id

    # --- Prüfen, ob E-Mail gesperrt wurde ---
    banned_entry = session.exec(
        select(BannedEmail).where(BannedEmail.email == "bantest@example.com")
    ).first()
    assert banned_entry is not None
    assert data["banned_email"] == "bantest@example.com"
