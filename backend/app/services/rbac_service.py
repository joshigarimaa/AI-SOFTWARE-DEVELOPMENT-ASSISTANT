
from app.database.models.permission import Permission
from app.database.models.role import Role
from app.database.models.user import User
from sqlalchemy.orm import Session


def get_user_by_id(db: Session, user_id: int) -> User | None:
    """Retrieve a user by their database ID."""
    return db.query(User).filter(User.id == user_id).first()

def get_role_by_name(db: Session, name: str) -> Role | None:
    return db.query(Role).filter(Role.name == name).first()


def get_permission_by_name(
    db: Session,
    name: str,
) -> Permission | None:
    return db.query(Permission).filter(Permission.name == name).first()


def create_role(
    db: Session,
    name: str,
    description: str | None = None,
) -> Role:
    existing_role = get_role_by_name(db, name)

    if existing_role:
        raise ValueError("Role already exists.")

    role = Role(name=name, description=description)
    db.add(role)
    db.commit()
    db.refresh(role)

    return role


def create_permission(
    db: Session,
    name: str,
    description: str | None = None,
) -> Permission:
    existing_permission = get_permission_by_name(db, name)

    if existing_permission:
        raise ValueError("Permission already exists.")

    permission = Permission(
        name=name,
        description=description,
    )
    db.add(permission)
    db.commit()
    db.refresh(permission)

    return permission


def assign_role_to_user(
    db: Session,
    user: User,
    role_name: str,
) -> User:
    role = get_role_by_name(db, role_name)

    if not role:
        raise ValueError("Role not found.")

    if role not in user.roles:
        user.roles.append(role)
        db.commit()
        db.refresh(user)

    return user


def assign_permission_to_role(
    db: Session,
    role_name: str,
    permission_name: str,
) -> Role:
    role = get_role_by_name(db, role_name)
    permission = get_permission_by_name(db, permission_name)

    if not role:
        raise ValueError("Role not found.")

    if not permission:
        raise ValueError("Permission not found.")

    if permission not in role.permissions:
        role.permissions.append(permission)
        db.commit()
        db.refresh(role)

    return role


def user_has_permission(
    db: Session,
    user: User,
    permission_name: str,
) -> bool:
    if user.is_superuser:
        return True

    return any(
        permission.name == permission_name
        for role in user.roles
        for permission in role.permissions
    )
