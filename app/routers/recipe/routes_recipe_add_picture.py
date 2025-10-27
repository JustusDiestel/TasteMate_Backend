import os
from io import BytesIO
from typing import List

from PIL import Image
from fastapi import UploadFile, File
from sqlmodel import select
from starlette import status
from starlette.exceptions import HTTPException
from starlette.requests import Request

from . import router
from ...database.models import SessionDep, RecipeDB, PictureDB
from ...dependencies import PROJECT_NAME, MAX_IMAGES_PER_RECIPE, MAX_IMAGE_SIZE, limiter, UPLOAD_DIR, ALLOWED_EXTENSIONS
from ...helpers.auth_helpers import user_dep
from ...helpers.recipe_helper import PictureIdResponse


@router.post(
    "/add/pictures/{recipe_id}",
    tags=["recipe"],
    summary=f"Upload recipe pictures to {PROJECT_NAME}",
    description=(
            "Upload one or more pictures for a recipe. "
            f"A recipe may have up to {MAX_IMAGES_PER_RECIPE} pictures total. "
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
    if current_count >= MAX_IMAGES_PER_RECIPE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Recipe already has {MAX_IMAGES_PER_RECIPE} pictures",
        )

    # --- validate upload count ---
    if len(files) + current_count > MAX_IMAGES_PER_RECIPE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Upload would exceed max of {MAX_IMAGES_PER_RECIPE} pictures",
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
