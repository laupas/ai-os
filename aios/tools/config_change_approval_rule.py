from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.document_yaml import DocumentYaml
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.users.permission import Permission
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.config_delete_tool import ConfigDeleteTool
from aios.tools.config_put_tool import ConfigPutTool

_CONFIG_PREFIX = AiosToolServer.TOOL_PREFIX + "config_"
_WRITES = {
    AiosToolServer.TOOL_PREFIX + ConfigPutTool.NAME: "save",
    AiosToolServer.TOOL_PREFIX + ConfigDeleteTool.NAME: "delete",
}


class ConfigChangeApprovalRule(ApprovalRule):
    """The `config_*` tools belong to the configurator agent alone, whatever an
    agent was granted: an agent that could change agents could grant itself anything.
    Every change is asked of an administrator, with the whole document shown."""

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
        document = call.tool_input.get("document")
        name = call.tool_input.get("name") or (
            document.get("id") or document.get("name") if isinstance(document, dict) else None
        )
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Allow ai-os to {action} this in {kind}?",
                fields=[PreviewField(label="Name", value=str(name))] if name else [],
                sections=DocumentYaml.sections(document),
            ),
            Permission.ADMINISTER,
        )
