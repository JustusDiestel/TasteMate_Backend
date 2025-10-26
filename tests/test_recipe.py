import io
import time

from PIL import Image
from sqlmodel import select
from starlette import status

from app.database.models import LikeStatus, RecipeLikeDislikeDB
from app.dependencies import MAX_IMAGE_SIZE


def test_add_recipe(logged_in_client, session):
    payload = {
        "title": "My Test Recipe",
        "description": "A simple recipe for testing",
        "steps": [
            {"number": 1, "description": "Mix ingredients", "time_minutes": 5},
            {"number": 2, "description": "Bake at 180C", "time_minutes": 30},
        ],
        "ingredients": [
            {"name": "Flour", "unit": "g", "amount": 200.0},
            {"name": "Sugar", "unit": "g", "amount": 100.0},
        ],
        "tags": [{"name": "Dessert"}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    assert resp.status_code == status.HTTP_200_OK, resp.text
    data = resp.json()
    assert "recipe_id" in data
    assert isinstance(data["recipe_id"], int)


def test_add_recipe_duplicate_title(logged_in_client, session):
    """Should return 409 if recipe title already exists for the user."""
    payload = {
        "title": "Duplicate Title",
        "description": "Test duplicate recipe",
        "steps": [{"number": 1, "description": "Do something", "time_minutes": 5}],
        "ingredients": [{"name": "Flour", "unit": "g", "amount": 100.0}],
    }

    # First creation
    resp1 = logged_in_client.post("/recipes/add", json=payload)
    assert resp1.status_code == status.HTTP_200_OK

    # Second creation should fail
    resp2 = logged_in_client.post("/recipes/add", json=payload)
    assert resp2.status_code == status.HTTP_409_CONFLICT
    assert "already exists" in resp2.text


def test_upload_pictures(logged_in_client, session, tmp_path):
    """Upload one valid picture to a recipe."""
    # --- create recipe first ---
    recipe_payload = {
        "title": "Picture Recipe",
        "description": "Recipe with a picture",
        "steps": [{"number": 1, "description": "Do stuff", "time_minutes": 5}],
        "ingredients": [{"name": "Egg", "unit": "pcs", "amount": 2}],
    }

    resp = logged_in_client.post("/recipes/add", json=recipe_payload)
    recipe_id = resp.json()["recipe_id"]

    # --- create fake image ---
    img = Image.new("RGB", (50, 50), color="red")
    img_bytes = io.BytesIO()
    img.save(img_bytes, format="PNG")
    img_bytes.seek(0)

    files = {"files": ("test.png", img_bytes, "image/png")}

    resp = logged_in_client.post(f"/recipes/add/pictures/{recipe_id}", files=files)
    assert resp.status_code == status.HTTP_200_OK, resp.text


def test_upload_pictures_invalid_filetype(logged_in_client, session):
    """Should reject unsupported file types."""
    recipe_payload = {
        "title": "Invalid File Recipe",
        "steps": [{"number": 1, "description": "Do stuff", "time_minutes": 1}],
        "ingredients": [{"name": "Water", "unit": "ml", "amount": 100}],
    }

    resp = logged_in_client.post("/recipes/add", json=recipe_payload)
    recipe_id = resp.json()["recipe_id"]

    bad_file = io.BytesIO(b"not an image")
    files = {"files": ("test.txt", bad_file, "text/plain")}

    resp = logged_in_client.post(f"/recipes/add/pictures/{recipe_id}", files=files)
    assert resp.status_code == status.HTTP_400_BAD_REQUEST
    assert "Unsupported file type" in resp.text


def test_get_recipe_picture(logged_in_client, session, tmp_path):
    """Test that we can retrieve a stored picture file."""
    # --- create recipe ---
    payload = {
        "title": "Get Picture Recipe",
        "steps": [{"number": 1, "description": "Do stuff", "time_minutes": 5}],
        "ingredients": [{"name": "Egg", "unit": "pcs", "amount": 1}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    recipe_id = resp.json()["recipe_id"]

    # --- upload picture ---
    img = Image.new("RGB", (50, 50), color="blue")
    img_bytes = io.BytesIO()
    img.save(img_bytes, format="PNG")
    img_bytes.seek(0)
    files = {"files": ("pic.png", img_bytes, "image/png")}

    resp = logged_in_client.post(f"/recipes/add/pictures/{recipe_id}", files=files)
    assert resp.status_code == 200

    id = resp.json()[0]["picture_id"]

    # --- check picture retrieval ---
    resp = logged_in_client.get(f"/recipes/picture/{recipe_id}/{id}")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("image/")


def test_upload_picture_too_large(logged_in_client, session):
    """Should return 413 if uploaded image exceeds MAX_IMAGE_SIZE (10MB)."""
    recipe_payload = {
        "title": "Too Large Image Recipe",
        "steps": [{"number": 1, "description": "Do stuff", "time_minutes": 5}],
        "ingredients": [{"name": "Flour", "unit": "g", "amount": 100}],
    }

    # --- create recipe ---
    resp = logged_in_client.post("/recipes/add", json=recipe_payload)
    recipe_id = resp.json()["recipe_id"]

    # --- create oversized "image" ---
    # Generate ~11MB of random bytes (not even a valid image, just to trigger size check early)
    big_bytes = io.BytesIO(b"x" * (MAX_IMAGE_SIZE + 1024 * 1024))
    files = {"files": ("too_big.png", big_bytes, "image/png")}

    # --- upload should fail with 413 ---
    resp = logged_in_client.post(f"/recipes/add/pictures/{recipe_id}", files=files)
    assert resp.status_code == status.HTTP_413_CONTENT_TOO_LARGE
    assert "exceeds" in resp.text or "too large" in resp.text


def test_like_recipe(logged_in_client, session):
    """User can like a recipe."""
    recipe_payload = {
        "title": "Likeable Recipe",
        "description": "A recipe to be liked",
        "steps": [{"number": 1, "description": "Cook it", "time_minutes": 10}],
        "ingredients": [{"name": "Tomato", "unit": "pcs", "amount": 2}],
    }

    resp = logged_in_client.post("/recipes/add", json=recipe_payload)
    assert resp.status_code == status.HTTP_200_OK
    recipe_id = resp.json()["recipe_id"]

    # --- like recipe ---
    resp = logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")
    assert resp.status_code == status.HTTP_200_OK

    # --- verify in DB ---
    db_entry = session.scalar(
        select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id)
    )
    assert db_entry is not None
    assert db_entry.like_status == LikeStatus.LIKE


def test_update_like_to_dislike(logged_in_client, session):
    """User can change like to dislike via PUT."""
    payload = {
        "title": "Change Reaction Recipe",
        "steps": [{"number": 1, "description": "Mix stuff", "time_minutes": 5}],
        "ingredients": [{"name": "Water", "unit": "ml", "amount": 50}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    recipe_id = resp.json()["recipe_id"]

    # --- like first ---
    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    # --- update to dislike ---
    resp = logged_in_client.put(f"/recipes/preferences/dislike/{recipe_id}")
    assert resp.status_code == status.HTTP_200_OK

    # --- verify in DB ---
    db_entry = session.scalar(
        select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id)
    )
    assert db_entry.like_status == LikeStatus.DISLIKE


def test_like_nonexistent_recipe(logged_in_client, session):
    """Should return 404 if recipe does not exist."""
    resp = logged_in_client.post("/recipes/preferences/like/999999")
    assert resp.status_code == status.HTTP_404_NOT_FOUND
    assert "not found" in resp.text.lower()


def test_like_recipe_twice_same_status(logged_in_client, session):
    """Second like with same status should just update timestamp."""
    payload = {
        "title": "Double Like Recipe",
        "steps": [{"number": 1, "description": "Mix again", "time_minutes": 5}],
        "ingredients": [{"name": "Sugar", "unit": "g", "amount": 50}],
    }

    resp = logged_in_client.post("/recipes/add", json=payload)
    recipe_id = resp.json()["recipe_id"]

    # --- first like ---
    logged_in_client.post(f"/recipes/preferences/like/{recipe_id}")

    # --- fetch timestamp ---
    first_entry = session.scalar(
        select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id)
    )
    old_changed_at = first_entry.changed_at

    time.sleep(0.01)
    session.expire_all()

    # --- second like ---
    resp2 = logged_in_client.put(f"/recipes/preferences/like/{recipe_id}")
    assert resp2.status_code == status.HTTP_200_OK

    # --- verify same status but newer timestamp ---
    updated_entry = session.scalar(
        select(RecipeLikeDislikeDB).where(RecipeLikeDislikeDB.recipe_id == recipe_id)
    )
    assert updated_entry.like_status == LikeStatus.LIKE
    assert updated_entry.changed_at > old_changed_at
