
from sqlalchemy import Column, ForeignKey, Integer

from app.database.base import Base


class UserRole(Base):
    """Associates users with their assigned roles."""

    __tablename__ = "user_roles"

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )

    role_id = Column(
        Integer,
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )
