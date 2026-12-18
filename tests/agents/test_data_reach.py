from aios.agents.data_reach import DataReach
from aios.approvals.permission_settings import PermissionSettings
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_document_store import InMemoryDocumentStore


def _collection(configurable: ConfigurableCollections | None, **fields: object) -> Collection:
    definition = CollectionDefinition(**fields)  # type: ignore[arg-type]
    if configurable is not None:
        configurable.apply(definition)
    return Collection(definition, InMemoryDocumentStore())


def test_it_says_what_every_agent_gets_and_who_approves() -> None:
    configurable = ConfigurableCollections()
    agents: Collection[Agent] = Collection(
        CollectionDefinition(name="agents", entity=Agent), InMemoryDocumentStore()
    )
    permissions = PermissionSettings(
        lambda: {"data:users": DataAccess.READ, "data:memories": DataAccess.WRITE},
        agents,
        configurable,
    )
    reach = DataReach(
        CollectionRegistry(
            [
                _collection(
                    configurable,
                    name="memories",
                    entity=Memory,
                    agent_access=AgentAccess.WRITE,
                    agent_writes_need_approval=False,
                    write_permission=Permission.MANAGE_SHARED_MEMORIES,
                    owner_field="user_id",
                ),
                _collection(
                    configurable,
                    name="users",
                    entity=User,
                    agent_access=AgentAccess.WRITE,
                    write_permission=Permission.MANAGE_PEOPLE,
                ),
                _collection(configurable, name="notes", entity=Memory),
                _collection(None, name="roles", entity=User),
            ]
        ),
        permissions,
    )
    assert reach.rows() == [
        {
            "collection": "memories",
            "global": "write",
            "configurable": True,
            "owned": True,
            "approval": "shared",
            "approver": "manage_shared_memories",
        },
        {
            "collection": "notes",
            "global": "none",
            "configurable": True,
            "owned": False,
            "approval": "always",
            "approver": "approve",
        },
        {
            "collection": "users",
            "global": "read",
            "configurable": True,
            "owned": False,
            "approval": "always",
            "approver": "manage_people",
        },
    ]
