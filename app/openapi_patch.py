from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.dependencies import PROJECT_NAME


def patch_openapi(app: FastAPI) -> None:
    def _remove_anyof_null(schema: dict) -> None:
        """
        Recursively removes:
          anyOf:
            - {type: X}
            - {type: 'null'}
        and replaces it with:
          type: X
          nullable: false
        """
        if isinstance(schema, dict):

            # Detect & rewrite `anyOf` with a null option
            if "anyOf" in schema:
                anyof = schema["anyOf"]
                if (
                        isinstance(anyof, list)
                        and len(anyof) == 2
                        and isinstance(anyof[0], dict)
                        and isinstance(anyof[1], dict)
                        and anyof[1].get("type") == "null"
                        and "type" in anyof[0]
                ):
                    original_type = anyof[0]["type"]
                    schema.pop("anyOf", None)
                    schema["type"] = original_type
                    schema["nullable"] = False

            # Recurse deeper
            for value in schema.values():
                _remove_anyof_null(value)

        elif isinstance(schema, list):
            for item in schema:
                _remove_anyof_null(item)

    def _fix_array_items(schema: dict) -> None:
        """
        Ensures all schemas with `type: array` include an `items` field.
        Defaults to string items when missing.
        """
        if isinstance(schema, dict):

            # Fix missing items
            if schema.get("type") == "array" and "items" not in schema:
                schema["items"] = {"type": "string"}

            # Recurse
            for value in schema.values():
                _fix_array_items(value)

        elif isinstance(schema, list):
            for item in schema:
                _fix_array_items(item)

    def _fix_exclusive_minimum(schema: dict) -> None:
        """
        Converts OpenAPI 3.1 numeric-exclusiveMinimum to 3.0 boolean form.

        From:
          exclusiveMinimum: 0
        To:
          minimum: 0
          exclusiveMinimum: true
        """
        if isinstance(schema, dict):

            if "exclusiveMinimum" in schema and isinstance(schema["exclusiveMinimum"], (int, float)):
                value = schema["exclusiveMinimum"]
                schema["exclusiveMinimum"] = True
                schema["minimum"] = value

            # Recurse
            for value in schema.values():
                _fix_exclusive_minimum(value)

        elif isinstance(schema, list):
            for item in schema:
                _fix_exclusive_minimum(item)

    def custom_openapi() -> dict[str, Any]:
        description = f"""
        {PROJECT_NAME} helps you do awesome stuff.
        Simple Rezept Matching App
        """

        openapi_schema = get_openapi(
            title=PROJECT_NAME,
            description=description,
            version="0.0.1",
            openapi_version="3.0.4",
            routes=app.routes,
        )

        # ----- apply patches -----
        _remove_anyof_null(openapi_schema)
        _fix_array_items(openapi_schema)
        _fix_exclusive_minimum(openapi_schema)

        # ----- custom tags -----
        openapi_schema["tags"] = [
            {"name": "auth", "description": "🔐 Authentication"},
            {"name": "password", "description": "🔑 Password"},
            {"name": "user", "description": "🙎‍♂️🙎‍♀️ User Information"},
            {"name": "recipe", "description": "🥘‍ Recipes"},
            {"name": "preferences", "description": "❤️‍ Recipe Preferences"},
            {"name": "history", "description": "🕖 Like/Dislike History"},
            {"name": "search", "description": "🔎 Search"},
            {"name": "admin", "description": "👨‍💻 Admin"},
        ]

        # ----- logo -----
        openapi_schema["info"]["x-logo"] = {
            "url": "https://fastapi.tiangolo.com/img/logo-margin/logo-teal.png"
        }

        app.openapi_schema = openapi_schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[assignment]
