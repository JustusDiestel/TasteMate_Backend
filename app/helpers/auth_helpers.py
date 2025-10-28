import hashlib
import json
import re
import uuid
from datetime import timedelta
from typing import Annotated

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlmodel import Session, select
from starlette import status
from starlette.exceptions import HTTPException

from app.database.models import UserDB, UserRole, SessionDep
from app.dependencies import ACCESS_TOKEN_EXPIRE_MINUTES, REFRESH_TOKEN_EXPIRE_MINUTES, RedisDep


class Token(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str


class UserData(BaseModel):
    id: int
    name: str
    role: UserRole


class FullUserData(BaseModel):
    id: int
    name: str
    email: str
    role: UserRole


class RefreshTokenData(BaseModel):
    user_id: int
    access_token: str


oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")


def is_email(s: str) -> bool:
    return bool(re.compile(r"^[\w\.-]+@[\w\.-]+\.\w+$").match(s))


def is_valid_username(s: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]+", s))


def is_existing_email(email: str, session: Session) -> bool:
    statement = select(UserDB).where(UserDB.email == email)
    result = session.exec(statement).first()
    return result is not None


def get_user_by_email(email: str, session: Session) -> UserDB | None:
    statement = select(UserDB).where(UserDB.email == email)
    return session.exec(statement).first()


def get_user_by_name(name: str, session: Session) -> UserDB | None:
    statement = select(UserDB).where(UserDB.name == name)
    return session.exec(statement).first()


def get_user_by_id(user_id: int, session: Session) -> UserDB | None:
    statement = select(UserDB).where(UserDB.user_id == user_id)
    return session.exec(statement).first()


async def store_redis_session(user: UserDB | None, redis_client: Redis) -> Token:
    if user is None or user.user_id is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User ot their id was none")

    raw_access = str(uuid.uuid4()) + str(user.user_id)
    raw_refresh = str(uuid.uuid4()) + str(user.user_id)

    access_token = hashlib.sha256(raw_access.encode()).hexdigest()
    refresh_token = hashlib.sha256(raw_refresh.encode()).hexdigest()

    user_data = UserData(id=user.user_id, name=user.name, role=user.role)

    token_data = RefreshTokenData(user_id=user.user_id, access_token=access_token)

    # Store access token with expiration
    await redis_client.setex(
        f"session:access:{access_token}", timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES), user_data.model_dump_json()
    )

    # Store refresh token with expiration
    await redis_client.setex(
        f"session:refresh:{refresh_token}",
        timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES),
        token_data.model_dump_json(),
    )

    return Token(access_token=access_token, refresh_token=refresh_token, token_type="bearer")


async def revoke_redis_session(refresh_token: str, access_token: str, redis_client: Redis) -> None:
    await redis_client.delete(f"session:refresh:{refresh_token}")
    await redis_client.delete(f"session:access:{access_token}")


async def get_authenticated_user(token: Annotated[str, Depends(oauth2_scheme)], redis_client: RedisDep) -> UserData:
    token = await redis_client.get(f"session:access:{token}")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials")

    return UserData.model_validate(json.loads(token))


async def get_authenticated_user_and_check_admin(
    token: Annotated[str, Depends(oauth2_scheme)], redis_client: RedisDep, session: SessionDep
) -> UserData:
    token = await redis_client.get(f"session:access:{token}")
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Could not validate credentials")

    user = UserData.model_validate(json.loads(token))
    user_db = get_user_by_id(user.id, session)
    if not user_db or user_db.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have the required permissions")

    return user


user_dep = Annotated[UserData, Depends(get_authenticated_user)]

admin_dep = Annotated[UserData, Depends(get_authenticated_user_and_check_admin)]
