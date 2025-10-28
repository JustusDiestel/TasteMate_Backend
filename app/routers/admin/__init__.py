from fastapi import APIRouter

router = APIRouter(prefix="/admin")
from . import routes_admin_users
