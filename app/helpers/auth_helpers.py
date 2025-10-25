import re

from sqlmodel import Session, select

from app.database.models import UserDB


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
