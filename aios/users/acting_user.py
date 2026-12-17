from pydantic import BaseModel

from aios.entities.users.permission import Permission
from aios.entities.users.user import User


class ActingUser(BaseModel):
    """A user with the rights they act with, wherever they came in."""

    user: User
    permissions: set[Permission]

    def can(self, permission: Permission) -> bool:
        return permission in self.permissions
