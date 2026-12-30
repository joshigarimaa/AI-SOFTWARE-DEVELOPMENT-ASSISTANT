
from app.api.routes.auth import get_current_user
from app.database.models.user import User
from fastapi import Depends, HTTPException, status


def require_permission(permission_name: str):
    """Create a dependency that checks a user's permission."""

    def permission_checker(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.is_superuser:
            return current_user

        has_permission = any(
            permission.name == permission_name
            for role in current_user.roles
            for permission in role.permissions
        )

        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )

        return current_user

    return permission_checker
