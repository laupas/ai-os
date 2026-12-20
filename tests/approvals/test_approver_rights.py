from aios.approvals.approver_rights import ApproverRights
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.in_memory_document_store import InMemoryDocumentStore


def _rights() -> ApproverRights:
    store = InMemoryDocumentStore()
    return ApproverRights(
        CollectionRegistry(
            [
                Collection(
                    CollectionDefinition(
                        name="memories",
                        entity=Memory,
                        agent_access=AgentAccess.WRITE,
                        write_permission=Permission.MANAGE_SHARED_MEMORIES,
                    ),
                    store,
                ),
                # Agents cannot write it, so its right approves nothing.
                Collection(
                    CollectionDefinition(
                        name="users", entity=User, write_permission=Permission.VIEW_LOGS
                    ),
                    store,
                ),
            ]
        )
    )


def test_the_approve_family_the_change_rights_and_the_write_rights_of_writable_collections() -> (
    None
):
    assert _rights().permissions() == {
        Permission.APPROVE,
        Permission.APPROVE_OWN,
        Permission.APPROVE_TEAM,
        Permission.ADMINISTER,
        Permission.MANAGE_AGENTS,
        Permission.MANAGE_SKILLS,
        Permission.MANAGE_CONNECTORS,
        Permission.MANAGE_TRIGGERS,
        Permission.MANAGE_SHARED_MEMORIES,
    }


def test_any_one_of_them_is_enough() -> None:
    rights = _rights()
    assert rights.any_held({Permission.CHAT, Permission.MANAGE_SHARED_MEMORIES})
    assert not rights.any_held({Permission.CHAT, Permission.VIEW_LOGS})
