from fastapi import APIRouter

router = APIRouter(prefix="/admin")

from . import routes_admin_users, routes_block_users, routes_admin_monitor, router_recipe_modify
