from typing import Any

from pydantic import BaseModel, ValidationError

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.document_diff import DocumentDiff
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.data_access import DataAccess
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.storage.collection_registry import CollectionRegistry
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.data_delete_tool import DataDeleteTool
from aios.tools.data_put_tool import DataPutTool
from aios.tools.document_names import DocumentNames

_DATA_PREFIX = AiosToolServer.TOOL_PREFIX + "data_"
_WRITES = {
    AiosToolServer.TOOL_PREFIX + DataPutTool.NAME: "save",
    AiosToolServer.TOOL_PREFIX + DataDeleteTool.NAME: "delete",
}


class DataAccessApprovalRule(ApprovalRule):
    """Refuses data tools beyond what `permissions` give the calling agent on a
    collection (`data:<collection>`), and asks before a write when they say `ask`,
    when the collection's definition says writes need approval, or when the write
    creates, changes or deletes a document shared with others. A change to a group
    granting a guarded right, or to a user in one, is for an administrator to
    approve, not for whoever may write users and groups (`manage_people`). A write
    to a collection in `CHECKED` carries the change, for whoever could make that very
    write themselves (`TriggerWriteApprover`)."""

    CHECKED = frozenset({"triggers"})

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
        raw = call.tool_input.get("document")
        document = DocumentNames.taken(definition, raw) if isinstance(raw, dict) else None
        id_ = DocumentNames.key(definition, call.tool_input) or (document or {}).get("id")
        old = self._current(collection, call, str(id_)) if id_ else None
        new = None if action == "delete" else self._parsed(collection, call, document or {})
        change, sections = DocumentDiff.change(old, new)
        label = "Name" if DocumentNames.named(definition) else "Id"
        fields = [PreviewField(label=label, value=str(id_))] if id_ else []
        preview = ApprovalPreview(
            title=f"Allow ai-os to {action} this in {name}?",
            fields=[*fields, change],
            sections=sections,
        )
        if name in self.CHECKED:
            # Whoever could write this very document may approve it (`ApproverCheck`).
            return PolicyDecision.ask_about(
                preview,
                Permission.ADMINISTER,
                ApprovalChange(
                    kind=f"data:{name}",
                    name=str(id_ or ""),
                    action="delete" if action == "delete" else "save",
                    document=new,
                ),
            )
        return PolicyDecision.ask_about(
            preview,
            Permission.ADMINISTER
            if self._touches_guarded(name, old, new)
            else definition.write_permission,
        )

    def _touches_guarded(
        self, name: str, old: dict[str, Any] | None, new: dict[str, Any] | None
    ) -> bool:
        """Whether the group, before or after, grants a guarded right, or the user,
        before or after, is in a group that does."""
        if name == "groups":
            return any(self._guarded(d.get("permissions")) for d in (old, new) if d)
        if name != "users":
            return False
        groups = self._registry.get("groups")
        if groups is None:
            return False
        for document in (old, new):
            for group_id in (document or {}).get("group_ids") or []:
                group = groups.get(str(group_id))
                if group is not None and self._guarded(group.model_dump().get("permissions")):
                    return True
        return False

    @staticmethod
    def _guarded(permissions: object) -> bool:
        for value in permissions if isinstance(permissions, (list, set, tuple)) else []:
            try:
                if Permission(str(value)).guarded:
                    return True
            except ValueError:
                continue
        return False

    @staticmethod
    def _current(
        collection: Collection[BaseModel], call: ToolCall, item_id: str
    ) -> dict[str, Any] | None:
        """The document as it is, if the user making the call may see it."""
        existing = collection.get(item_id)
        definition = collection.definition
        if existing is None or (
            definition.owner_field is not None and not definition.visible_to(existing, call.user)
        ):
            return None
        return existing.model_dump(mode="json", exclude_defaults=True)

    @staticmethod
    def _parsed(
        collection: Collection[BaseModel], call: ToolCall, document: dict[str, Any]
    ) -> dict[str, Any]:
        """The document as the write would store it, as far as can be known before."""
        owner = collection.definition.owner_field
        filled = {owner: call.user.id, **document} if owner else document
        try:
            return collection.parse(filled).model_dump(mode="json", exclude_defaults=True)
        except ValidationError:
            return document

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
