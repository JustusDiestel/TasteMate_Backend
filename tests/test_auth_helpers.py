import pytest
from sqlmodel import SQLModel, Session, create_engine

from app.database.models import UserDB
from app.helpers.auth_helpers import (
    is_email,
    is_valid_username,
    get_user_by_email,
    get_user_by_name,
    get_user_by_id,
)


@pytest.fixture
def session():
    # Setup in-memory SQLite database for testing
    engine = create_engine("sqlite:///:memory:")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def test_user(session):
    user = UserDB(email="test@example.com", password="secret", name="test_user")
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def test_is_email():
    assert is_email("hello@example.com")
    assert not is_email("hello.example.com")
    assert not is_email("hello@com")
    assert is_email("a.b-c_d@example-domain.org")


def test_is_valid_username():
    assert is_valid_username("User_123")
    assert is_valid_username("user-name")
    assert not is_valid_username("user name")
    assert not is_valid_username("user!name")
    assert not is_valid_username("user$name")


def test_get_user_by_email(session, test_user):
    user = get_user_by_email("test@example.com", session)
    assert user is not None
    assert user.email == "test@example.com"


def test_get_user_by_name(session, test_user):
    user = get_user_by_name("test_user", session)
    assert user is not None
    assert user.name == "test_user"


def test_get_user_by_id(session, test_user):
    user = get_user_by_id(test_user.user_id, session)
    assert user is not None
    assert user.user_id == test_user.user_id
