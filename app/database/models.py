from typing import Annotated, Generator, Any

from fastapi import Depends
from sqlmodel import SQLModel, Session, create_engine

from app.dependencies import DATABASE_URL


#######################################################################
########################### DB Models here ############################
#######################################################################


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
