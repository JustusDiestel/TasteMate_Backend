from enum import Enum
from typing import Annotated, Generator, Any, Optional

from fastapi import Depends
from sqlmodel import SQLModel, Session, create_engine, Field

from app.dependencies import DATABASE_URL


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"


#######################################################################
########################### DB Models here ############################
#######################################################################


class UserDB(SQLModel, table=True):
    __tablename__ = "USER"
    user_id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, nullable=False)
    name: str = Field(unique=True, nullable=False)
    password: str = Field(nullable=False)
    role: UserRole = Field(default=UserRole.USER, nullable=False)


#######################################################################
############################## Helper #################################
#######################################################################


def create_all_tables() -> None:
    SQLModel.metadata.create_all(engine)


engine = create_engine(DATABASE_URL)


def get_session() -> Generator[Session, Any, None]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
