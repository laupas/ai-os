from typing import Any

from pydantic import BaseModel

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.document_yaml import DocumentYaml
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.data_access import DataAccess
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.storage.collection import Collection
from aios.storage.collection_registry import CollectionRegistry
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.data_delete_tool import DataDeleteTool
from aios.tools.data_put_tool import DataPutTool

_DATA_PREFIX = AiosToolServer.TOOL_PREFIX + "data_"
_WRITES = {
    AiosToolServer.TOOL_PREFIX + DataPutTool.NAME: "save",
    AiosToolServer.TOOL_PREFIX + DataDeleteTool.NAME: "delete",
}


class DataAccessApprovalRule(ApprovalRule):
    """Refuses data tools beyond what `permissions` give the calling agent on a
    collection (`data:<collection>`), and asks before a write when they say `ask`,
    when the collection's definition says writes need approval, or when the write
    creates, changes or deletes a document shared with others."""

    def __init__(self, registry: CollectionRegistry, permissions: PermissionSettings) -> None:
        self._registry = registry
        self._permissions = permissions

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if not call.tool_name.startswith(_DATA_PREFIX) or "collection" not in call.tool_input:
            return None
        name = str(call.tool_input["collection"])
        collection = self._registry.get(name)
        access = (
            self._permissions.data(call.agent, collection.definition)
            if collection is not None
            else DataAccess.NONE
        )
        if collection is None or not access.allows_read():
            return PolicyDecision.deny(f"No readable collection called {name!r}.")
        action = _WRITES.get(call.tool_name)
        if action is None:
            return PolicyDecision.allow()
        definition = collection.definition
        if not access.allows_write():
            return PolicyDecision.deny(f"The collection {name!r} is read-only for this agent.")
        if (
            access is DataAccess.WRITE
            and not definition.agent_writes_need_approval
            and not self._touches_shared(collection, call.tool_input)
        ):
            return PolicyDecision.allow()
        document = call.tool_input.get("document")
        id_ = call.tool_input.get("id") or (
            document.get("id") if isinstance(document, dict) else None
        )
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Allow ai-os to {action} this in {name}?",
                fields=[PreviewField(label="Id", value=str(id_))] if id_ else [],
                sections=DocumentYaml.sections(document),
            ),
            definition.write_permission,
        )

    @staticmethod
    def _touches_shared(collection: Collection[BaseModel], tool_input: dict[str, Any]) -> bool:
        definition = collection.definition
        if definition.owner_field is None:
            return False
        document = tool_input.get("document")
        if isinstance(document, dict) and (
            definition.owner_field in document and document[definition.owner_field] is None
        ):
            return True
        target_id = document.get("id") if isinstance(document, dict) else tool_input.get("id")
        existing = collection.get(str(target_id)) if target_id is not None else None
        return existing is not None and definition.is_shared(existing)
