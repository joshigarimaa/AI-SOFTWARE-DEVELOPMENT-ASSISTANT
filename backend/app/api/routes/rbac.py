
from app.api.routes.auth import get_current_user
from app.core.permissions import require_permission
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.rbac import (
    PermissionAssignment,
    PermissionCreate,
    PermissionResponse,
    RoleAssignment,
    RoleCreate,
    RoleResponse,
    UserPermissionsResponse,
    UserRolesResponse,
)
from app.services import rbac_service
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

router = APIRouter(prefix="/rbac", tags=["Role-Based Access Control"])


@router.post(
    "/roles",
    response_model=RoleResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_role(
    role_data: RoleCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("manage_roles")),
):
    try:
        return rbac_service.create_role(
            db,
            role_data.name,
            role_data.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/permissions",
    response_model=PermissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_permission(
    permission_data: PermissionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("manage_permissions")),
):
    try:
        return rbac_service.create_permission(
            db,
            permission_data.name,
            permission_data.description,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/users/{user_id}/roles")
def assign_role(
    user_id: int,
    assignment: RoleAssignment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("manage_roles")),
):
    user = rbac_service.get_user_by_id(db, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    try:
        rbac_service.assign_role_to_user(
            db,
            user,
            assignment.role_name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {"message": "Role assigned successfully."}


@router.post("/roles/{role_name}/permissions")
def assign_permission(
    role_name: str,
    assignment: PermissionAssignment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("manage_permissions")),
):
    try:
        rbac_service.assign_permission_to_role(
            db,
            role_name,
            assignment.permission_name,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return {"message": "Permission assigned successfully."}


@router.get(
    "/users/{user_id}/roles",
    response_model=UserRolesResponse,
)
def get_user_roles(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if (
        current_user.id != user_id
        and not current_user.is_superuser
        and not rbac_service.user_has_permission(
            db,
            current_user,
            "manage_roles",
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view another user's roles.",
        )

    user = rbac_service.get_user_by_id(db, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    return UserRolesResponse(
        user_id=user.id,
        username=user.username,
        roles=[role.name for role in user.roles],
    )


@router.get(
    "/users/{user_id}/permissions",
    response_model=UserPermissionsResponse,
)
def get_user_permissions(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if (
        current_user.id != user_id
        and not current_user.is_superuser
        and not rbac_service.user_has_permission(
            db,
            current_user,
            "manage_roles",
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot view another user's permissions.",
        )

    user = rbac_service.get_user_by_id(db, user_id)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found.",
        )

    permissions = sorted(
        {
            permission.name
            for role in user.roles
            for permission in role.permissions
        }
    )

    return UserPermissionsResponse(
        user_id=user.id,
        username=user.username,
        permissions=permissions,
    )
