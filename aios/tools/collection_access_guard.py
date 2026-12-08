from pydantic import BaseModel

from aios.approvals.permission_settings import PermissionSettings
from aios.entities.agents.data_access import DataAccess
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_registry import CollectionRegistry
from aios.tools.tool_error import ToolError


class CollectionAccessGuard:
    """Hands out a collection only within the most any agent may get
    (`PermissionSettings.ceiling`), and of an owned collection only the documents of
    the turn user and those shared with everyone or a team of theirs. What the
    calling agent itself may do is decided before the call, by
    `DataAccessApprovalRule`."""

    def __init__(self, registry: CollectionRegistry, permissions: PermissionSettings) -> None:
        self._registry = registry
        self._permissions = permissions

    def readable(self, name: str) -> Collection[BaseModel]:
        collection = self._registry.get(name)
        if collection is None or not self._ceiling(collection).allows_read():
            raise ToolError(f"No readable collection called {name!r}.")
        return collection

    def writable(self, name: str) -> Collection[BaseModel]:
        collection = self.readable(name)
        if not self._ceiling(collection).allows_write():
            raise ToolError(f"The collection {name!r} is read-only for agents.")
        return collection

    def readable_names(self) -> list[str]:
        return [c.name for c in self._registry.all() if self._ceiling(c).allows_read()]

    def access(self, collection: Collection[BaseModel]) -> DataAccess:
        """What the global `permissions` give agents on it; one agent may have less."""
        return self._permissions.global_data(collection.definition)

    def _ceiling(self, collection: Collection[BaseModel]) -> DataAccess:
        return self._permissions.ceiling(collection.definition)

    @staticmethod
    def visible(collection: Collection[BaseModel], user: User) -> list[BaseModel]:
        return collection.filter(lambda item: collection.definition.visible_to(item, user))

    @staticmethod
    def get_visible(
        collection: Collection[BaseModel], item_id: str, user: User
    ) -> BaseModel | None:
        item = collection.get(item_id)
        if item is None or not collection.definition.visible_to(item, user):
            return None
        return item
