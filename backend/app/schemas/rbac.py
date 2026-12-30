
from pydantic import BaseModel, ConfigDict, Field


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=50)
    description: str | None = Field(default=None, max_length=255)


class RoleResponse(BaseModel):
    id: int
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class PermissionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=255)


class PermissionResponse(BaseModel):
    id: int
    name: str
    description: str | None = None

    model_config = ConfigDict(from_attributes=True)


class RoleAssignment(BaseModel):
    role_name: str = Field(min_length=2, max_length=50)


class PermissionAssignment(BaseModel):
    permission_name: str = Field(min_length=2, max_length=100)


class UserRolesResponse(BaseModel):
    user_id: int
    username: str
    roles: list[str]


class UserPermissionsResponse(BaseModel):
    user_id: int
    username: str
    permissions: list[str]
