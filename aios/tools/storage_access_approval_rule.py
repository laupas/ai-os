from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.data_access import DataAccess
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection
from aios.storages.storage_access import StorageAccess
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.file_delete_tool import FileDeleteTool
from aios.tools.file_list_tool import FileListTool
from aios.tools.file_read_tool import FileReadTool
from aios.tools.file_write_tool import FileWriteTool

PREFIX = AiosToolServer.TOOL_PREFIX
READS = {PREFIX + FileListTool.NAME, PREFIX + FileReadTool.NAME}
WRITE = PREFIX + FileWriteTool.NAME
DELETE = PREFIX + FileDeleteTool.NAME
PREVIEW_CHARS = 20_000


class StorageAccessApprovalRule(ApprovalRule):
    """The file tools are the grant of the storage they name, checked here for each
    call (`StorageAccess`): refused beyond what the storage gives the calling agent for
    the turn's user. Reading asks nobody; a save asks the user when the grant is
    `ask`; a delete always asks, whatever the grant."""

    def __init__(self, access: StorageAccess) -> None:
        self._access = access

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        tool = call.tool_name
        if tool not in READS and tool not in (WRITE, DELETE):
            return None
        name = str(call.tool_input.get("storage", ""))
        writes = tool in (WRITE, DELETE)
        refusal = self._access.refusal(
            name, call.agent, call.user, call.conversation_id, write=writes
        )
        if refusal is not None:
            return PolicyDecision.deny(refusal)
        if not writes:
            return PolicyDecision.allow()
        storage = self._access.get(name)
        access = (
            self._access.agent_access(storage, call.agent, call.user, call.conversation_id)
            if storage is not None
            else DataAccess.NONE
        )
        if tool == WRITE and access is DataAccess.WRITE:
            return PolicyDecision.allow()
        return PolicyDecision.ask_about(self._preview(name, tool, call))

    @staticmethod
    def _preview(storage: str, tool: str, call: ToolCall) -> ApprovalPreview:
        path = str(call.tool_input.get("path", ""))
        fields = [
            PreviewField(label="Storage", value=storage),
            PreviewField(label="Path", value=path),
        ]
        if tool == DELETE:
            return ApprovalPreview(title=f"Allow ai-os to delete this in {storage}?", fields=fields)
        source = str(call.tool_input.get("from") or "")
        if source:
            sections = [PreviewSection(format=PreviewFormat.FILE, body=source, label="File")]
        else:
            content = str(call.tool_input.get("content") or "")
            fmt = (
                PreviewFormat.HTML
                if path.lower().endswith((".html", ".htm"))
                else PreviewFormat.MARKDOWN
                if path.lower().endswith((".md", ".markdown"))
                else PreviewFormat.TEXT
            )
            body = content if len(content) <= PREVIEW_CHARS else content[:PREVIEW_CHARS] + "\n…"
            sections = [PreviewSection(format=fmt, body=body, label="Content")]
        return ApprovalPreview(
            title=f"Allow ai-os to save this in {storage}?", fields=fields, sections=sections
        )
