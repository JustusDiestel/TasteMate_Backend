import os
from datetime import datetime, timezone
from io import BytesIO
from typing import List

from PIL import Image
from fastapi import APIRouter, UploadFile, File
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse

from app.database.models import SessionDep, RecipeDB, TagDB, UnitDB, IngredientDB, StepDB, IngredientNameDB, PictureDB
from app.dependencies import PROJECT_NAME, limiter, MAX_IMAGE_SIZE
from app.helpers.auth_helpers import user_dep
from app.helpers.recipe_helper import RecipeCreate, RecipeIdResponse, PictureIdResponse

MAX_PICTURES = 10
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
UPLOAD_DIR = "recipe/pictures"

router = APIRouter(prefix="/recipes")


@router.post(
    "/add",
    tags=["recipe"],
    summary=f"Add a new recipe to {PROJECT_NAME} for the logged user",
    response_model=RecipeIdResponse,
    description=(
            "Create a new recipe entry including its title, description, steps, ingredients, and tags. "
            "Pictures are uploaded separately via `/recipes/{id}/pictures`. "
            "If any referenced ingredient, unit, or tag already exists, it will be reused."
    ),
    responses={
        status.HTTP_409_CONFLICT: {
            "description": "Recipe with same title already exists",
        },
        status.HTTP_422_UNPROCESSABLE_CONTENT: {
            "description": "Invalid recipe data (missing or malformed fields)",
        },
    },
)
@limiter.limit("10/minute")
async def add_recipe(
        recipe_data: RecipeCreate,
        session: SessionDep,
        request: Request,
        user: user_dep,
) -> RecipeIdResponse:
    # --- check if recipe already exists ---
    existing_recipe = session.scalar(
        select(RecipeDB).where(RecipeDB.title == recipe_data.title).where(RecipeDB.user_id == user.id)
    )
    if existing_recipe:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Recipe with this title already exists.",
        )

    # --- create new recipe ---
    recipe = RecipeDB(
        user_id=user.id,
        title=recipe_data.title,
        description=recipe_data.description,
        created_at=datetime.now(timezone.utc)
    )
    session.add(recipe)
    session.flush()

    # --- handle tags (reuse existing) ---
    if recipe_data.tags is None:
        recipe_data.tags = []
    for tag in recipe_data.tags:
        tag_db = session.exec(select(TagDB).where(TagDB.name == tag.name)).first()
        if not tag_db:
            tag_db = TagDB(name=tag.name)
            session.add(tag_db)
            session.flush()

        if tag_db not in recipe.tags:
            recipe.tags.append(tag_db)

    # --- handle ingredients (reuse units/names) ---
    for ing in recipe_data.ingredients:
        # Reuse or create IngredientName and Unit
        name = session.exec(select(IngredientNameDB).where(IngredientNameDB.name == ing.name)).first()
        if not name:
            name = IngredientNameDB(name=ing.name)
            session.add(name)
            session.flush()

        unit = session.exec(select(UnitDB).where(UnitDB.name == ing.unit)).first()
        if not unit:
            unit = UnitDB(name=ing.unit)
            session.add(unit)
            session.flush()

        ingredient = IngredientDB(name=name, unit=unit, amount=ing.amount, recipe_id=recipe.id)
        session.add(ingredient)
        session.flush()
        if ingredient not in recipe.ingredients:
            recipe.ingredients.append(ingredient)
        else:
            for ing_ex in recipe.ingredients:
                if ing_ex.name == ingredient.name:
                    ing_ex.amount += ingredient.amount

    # --- add steps ---
    for step_data in recipe_data.steps:
        step = StepDB(
            number=step_data.number,
            description=step_data.description,
            time_minutes=step_data.time_minutes,
        )
        recipe.steps.append(step)

    try:
        session.commit()
        session.refresh(recipe)
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A duplicate entry (recipe, tag, or ingredient) caused a conflict.",
        )

    if recipe.id is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Recipe ID was None after creation.",
        )

    return RecipeIdResponse(recipe_id=recipe.id)


@router.post(
    "/add/pictures/{recipe_id}",
    tags=["recipe"],
    summary=f"Upload recipe pictures to {PROJECT_NAME}",
    description=(
            "Upload one or more pictures for a recipe. "
            f"A recipe may have up to {MAX_PICTURES} pictures total. "
            "Each file must be a JPG, PNG, or WEBP image, "
            f"and may not exceed {MAX_IMAGE_SIZE / (1024 * 1024):.0f} MB. "
            "Files are saved to the server and linked to the recipe."
    ),
    response_model=List[PictureIdResponse],
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Invalid file or too many images"},
        status.HTTP_404_NOT_FOUND: {"description": "Recipe not found"},
        status.HTTP_413_CONTENT_TOO_LARGE: {
            "description": f"File too large (max {MAX_IMAGE_SIZE / (1024 * 1024):.0f} MB)"
        },
    },
)
@limiter.limit("10/minute")
async def upload_pictures(
        session: SessionDep,
        user: user_dep,
        request: Request,
        recipe_id: int,
        files: list[UploadFile] = File(..., description="One or more image files"),
) -> List[PictureIdResponse]:
    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    # --- count current pictures ---
    current_count = len(recipe.pictures)
    if current_count >= MAX_PICTURES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Recipe already has {MAX_PICTURES} pictures",
        )

    # --- validate upload count ---
    if len(files) + current_count > MAX_PICTURES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Upload would exceed max of {MAX_PICTURES} pictures",
        )

    os.makedirs(UPLOAD_DIR, exist_ok=True)

    # --- process uploads ---
    ids = []
    for file in files:
        if file.filename is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File must have a valid filename",
            )
        ext = file.filename.split(".")[-1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type: {ext}",
            )

        picture = PictureDB(recipe_id=recipe_id, url="placeholder")
        session.add(picture)
        session.flush()

        if picture.id is None:
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Picture ID was None after creation.",
            )
        ids.append(PictureIdResponse(picture_id=picture.id))

        try:
            picture.url = f"/recipes/picture/{recipe_id}/{picture.id}"

            save_directory = os.path.join(UPLOAD_DIR, str(recipe_id))
            os.makedirs(save_directory, exist_ok=True)

            filename = f"{picture.id}.webp"
            path = os.path.join(save_directory, filename)

            image_bytes = await file.read()
            if len(image_bytes) > MAX_IMAGE_SIZE:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail=f"File '{file.filename}' exceeds {MAX_IMAGE_SIZE / (1024 * 1024):.0f}MB limit",
                )
            with Image.open(BytesIO(image_bytes)) as img:
                img = img.convert("RGB")  # ensure consistent format
                img.save(path, "WEBP", quality=85)
        except (FileNotFoundError, IOError):
            session.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    session.commit()
    session.refresh(recipe)

    return ids


@router.get(
    "/picture/{recipe_id}/{picture_id}",
    tags=["recipe"],
    summary="Get a recipe picture",
    description=(
            "Retrieve a specific picture belonging to a recipe. "
            "Only accessible if the recipe and picture exist and belong to the logged-in user."
    ),
    responses={
        status.HTTP_200_OK: {"content": {"image/*": {}}},
        status.HTTP_404_NOT_FOUND: {"description": "Recipe or picture not found"},
    },
)
@limiter.limit("60/minute")
async def get_recipe_picture(
        recipe_id: int,
        picture_id: int,
        request: Request,
        session: SessionDep,
        user: user_dep,
) -> FileResponse:
    # --- check recipe ownership ---
    recipe = session.scalar(select(RecipeDB).where(RecipeDB.id == recipe_id, RecipeDB.user_id == user.id))
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found")

    # --- construct path ---
    save_directory = os.path.join(UPLOAD_DIR, str(recipe_id))
    path = os.path.join(save_directory, f"{picture_id}.webp")

    # --- find matching file ---
    if os.path.exists(path):
        return FileResponse(
            path,
            media_type=f"image/{path.split('.')[-1]}",
            filename=os.path.basename(path),
        )

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Picture file missing on server")
