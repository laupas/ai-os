from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.document_diff import DocumentDiff
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.users.permission import Permission
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.config_delete_tool import ConfigDeleteTool
from aios.tools.config_editor import ConfigEditor
from aios.tools.config_put_tool import ConfigPutTool

_CONFIG_PREFIX = AiosToolServer.TOOL_PREFIX + "config_"
_WRITES = {
    AiosToolServer.TOOL_PREFIX + ConfigPutTool.NAME: "save",
    AiosToolServer.TOOL_PREFIX + ConfigDeleteTool.NAME: "delete",
}


class ConfigChangeApprovalRule(ApprovalRule):
    """The `config_*` tools belong to the configurator agent alone, whatever an
    agent was granted: an agent that could change agents could grant itself anything.
    Every change is asked of an administrator, with what it changes and the whole
    document shown. The change is kept on the approval, so that somebody who may
    make exactly that change in the console may approve it too
    (`AgentChangeApprover`)."""

    def __init__(self, editor: ConfigEditor) -> None:
        self._editor = editor

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if not call.tool_name.startswith(_CONFIG_PREFIX):
            return None
        if call.agent != AgentCatalog.CONFIGURATOR:
            return PolicyDecision.deny(
                f"Only {AgentCatalog.CONFIGURATOR} may read or change the configuration."
            )
        action = _WRITES.get(call.tool_name)
        if action is None:
            return PolicyDecision.allow()
        kind = str(call.tool_input.get("kind", ""))
        raw = call.tool_input.get("document")
        document = raw if isinstance(raw, dict) else None
        name = str(call.tool_input.get("name") or (document or {}).get("id") or "")
        old, new = self._editor.compared(kind, document, name)
        change, sections = DocumentDiff.change(old, None if action == "delete" else new or {})
        fields = [PreviewField(label="Name", value=name)] if name else []
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Allow ai-os to {action} this in {kind}?",
                fields=[*fields, change],
                sections=sections,
            ),
            Permission.ADMINISTER,
            ApprovalChange(kind=kind, name=name, action=action, document=document),
        )
