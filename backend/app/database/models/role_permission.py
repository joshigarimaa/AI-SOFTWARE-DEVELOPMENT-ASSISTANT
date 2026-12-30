
from sqlalchemy import Column, ForeignKey, Integer

from app.database.base import Base


class RolePermission(Base):
    """Associates roles with their permissions."""

    __tablename__ = "role_permissions"

    role_id = Column(
        Integer,
        ForeignKey("roles.id", ondelete="CASCADE"),
        primary_key=True,
    )

    permission_id = Column(
        Integer,
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    )
