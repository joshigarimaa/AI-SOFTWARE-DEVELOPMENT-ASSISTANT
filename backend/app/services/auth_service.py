
from app.core.security import hash_password, verify_password
from app.database.models.user import User
from sqlalchemy.orm import Session


def get_user_by_id(db: Session, user_id: int):
    """Retrieve a user by ID."""

    return db.query(User).filter(
        User.id == user_id
    ).first()


def get_user_by_username(db: Session, username: str):
    """Retrieve a user by username."""

    return db.query(User).filter(
        User.username == username
    ).first()


def get_user_by_email(db: Session, email: str):
    """Retrieve a user by email."""

    return db.query(User).filter(
        User.email == email
    ).first()


def create_user(db: Session, user_data: dict):
    """Create a new user with a hashed password."""

    user_data = user_data.copy()

    plain_password = user_data.pop("password")

    user = User(
        **user_data,
        hashed_password=hash_password(plain_password),
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)

        return user

    except Exception:
        db.rollback()
        raise


def authenticate_user(
    db: Session,
    username: str,
    password: str,
):
    """Authenticate a user using username and password."""

    user = get_user_by_username(db, username)

    if not user:
        return None

    if not user.is_active:
        return None

    if not verify_password(password, user.hashed_password):
        return None

    return user
