from aios.agents.data_reach import DataReach
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.in_memory_document_store import InMemoryDocumentStore


def _collection(**fields: object) -> Collection:
    return Collection(CollectionDefinition(**fields), InMemoryDocumentStore())  # type: ignore[arg-type]


def test_it_says_what_the_data_tools_reach_and_who_approves() -> None:
    reach = DataReach(
        CollectionRegistry(
            [
                _collection(
                    name="memories",
                    entity=Memory,
                    agent_access=AgentAccess.WRITE,
                    agent_writes_need_approval=False,
                    write_permission=Permission.MANAGE_SHARED_MEMORIES,
                    owner_field="user_id",
                ),
                _collection(
                    name="users",
                    entity=User,
                    agent_access=AgentAccess.WRITE,
                    write_permission=Permission.MANAGE_USERS,
                ),
                _collection(name="notes", entity=Memory, agent_access=AgentAccess.READ),
                _collection(name="roles", entity=User),
            ]
        )
    )
    assert reach.rows() == [
        {
            "collection": "memories",
            "write": True,
            "owned": True,
            "approval": "shared",
            "approver": "manage_shared_memories",
        },
        {"collection": "notes", "write": False, "owned": False, "approval": None, "approver": None},
        {
            "collection": "users",
            "write": True,
            "owned": False,
            "approval": "always",
            "approver": "manage_users",
        },
    ]
