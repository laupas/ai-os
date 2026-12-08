from aios.storage.agent_access import AgentAccess
from aios.storage.collection_definition import CollectionDefinition


class ConfigurableCollections:
    """The collections whose agent access `permissions` may set (`data:<name>`),
    with their built-in access as the default. Only those passed through `apply`:
    the configuration collections and the secrets never are."""

    def __init__(self) -> None:
        self._defaults: dict[str, AgentAccess] = {}

    def apply(self, definition: CollectionDefinition) -> CollectionDefinition:
        self._defaults[definition.name] = definition.agent_access
        return definition

    def includes(self, name: str) -> bool:
        return name in self._defaults

    def defaults(self) -> dict[str, AgentAccess]:
        return dict(self._defaults)
