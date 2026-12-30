
from app.database.models.permission import Permission
from app.database.models.role import Role
from app.database.models.user import User
from app.database.session import SessionLocal
from sqlalchemy.orm import Session

DEFAULT_PERMISSIONS = {
    "manage_roles": "Create and assign roles.",
    "manage_permissions": "Create and assign permissions.",
    "execute_agents": "Execute AI agents.",
    "approve_actions": "Approve or reject sensitive actions.",
    "manage_repositories": "Manage connected repositories.",
    "manage_documents": "Manage indexed documents.",
    "review_code": "Perform code reviews.",
    "view_own_conversations": "View personal conversations.",
    "view_own_executions": "View personal agent executions.",
}

DEFAULT_ROLES = {
    "admin": {
        "description": "Administrator with full application permissions.",
        "permissions": list(DEFAULT_PERMISSIONS.keys()),
    },
    "developer": {
        "description": "Developer with development and agent permissions.",
        "permissions": [
            "execute_agents",
            "manage_repositories",
            "manage_documents",
            "review_code",
            "view_own_conversations",
            "view_own_executions",
        ],
    },
    "user": {
        "description": "Standard user with basic assistant permissions.",
        "permissions": [
            "execute_agents",
            "view_own_conversations",
            "view_own_executions",
        ],
    },
}


def seed_rbac(db: Session) -> None:
    # Create missing permissions.
    for name, description in DEFAULT_PERMISSIONS.items():
        permission = (
            db.query(Permission)
            .filter(Permission.name == name)
            .first()
        )

        if permission is None:
            db.add(
                Permission(
                    name=name,
                    description=description,
                )
            )

    db.flush()

    # Create missing roles and assign permissions.
    for name, config in DEFAULT_ROLES.items():
        role = (
            db.query(Role)
            .filter(Role.name == name)
            .first()
        )

        if role is None:
            role = Role(
                name=name,
                description=config["description"],
            )
            db.add(role)
            db.flush()

        for permission_name in config["permissions"]:
            permission = (
                db.query(Permission)
                .filter(Permission.name == permission_name)
                .first()
            )

            if permission is None:
                raise ValueError(
                    f"Permission '{permission_name}' was not found."
                )

            if permission not in role.permissions:
                role.permissions.append(permission)

    db.flush()

    # Assign the admin role to existing superusers.
    admin_role = (
        db.query(Role)
        .filter(Role.name == "admin")
        .first()
    )

    if admin_role is None:
        raise ValueError("Admin role could not be created.")

    superusers = (
        db.query(User)
        .filter(User.is_superuser.is_(True))
        .all()
    )

    for user in superusers:
        if admin_role not in user.roles:
            user.roles.append(admin_role)

    db.commit()

    print("RBAC roles and permissions seeded successfully.")

    for role_name in DEFAULT_ROLES:
        role = (
            db.query(Role)
            .filter(Role.name == role_name)
            .first()
        )

        print(
            f"Role: {role.name} | "
            f"Permissions: {len(role.permissions)}"
        )

    print(f"Administrator accounts assigned: {len(superusers)}")


if __name__ == "__main__":
    db = SessionLocal()

    try:
        seed_rbac(db)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
