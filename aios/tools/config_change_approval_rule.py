from collections.abc import Callable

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
from aios.tools.config_change_check import ConfigChangeCheck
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
    (`AgentChangeApprover`).

    When whoever asked could not approve the change themselves, it is not asked at
    once: the configurator is told why, so it can tell them and offer to drop what
    needs an administrator, or to send it on unchanged (`for_administrator`). Asked
    without that, they would see a question they cannot answer."""

    FOR_ADMINISTRATOR = "for_administrator"

    def __init__(
        self, editor: ConfigEditor, check: Callable[[], ConfigChangeCheck | None] = lambda: None
    ) -> None:
        self._editor = editor
        # A getter: the check is built after this rule, by the web console.
        self._check = check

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
        document = self._editor.completed(kind, raw) if isinstance(raw, dict) else None
        name = str(call.tool_input.get("name") or (document or {}).get("id") or "")
        approval_change = ApprovalChange(kind=kind, name=name, action=action, document=document)
        if call.tool_input.get(self.FOR_ADMINISTRATOR) is not True:
            check = self._check()
            reason = check.why_administrator(call.user, approval_change) if check else None
            if reason is not None:
                return PolicyDecision.deny(self._needs_administrator(call.user.name, reason))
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
            approval_change,
        )

    @classmethod
    def _needs_administrator(cls, user: str, reason: str) -> str:
        return (
            f"Not saved and not asked yet: {user} cannot approve this change themselves, "
            f"only an administrator can, because {reason}. Tell {user} this in their "
            "language, name the lines of the document that cause it, and let them choose: "
            "(1) you remove or change those lines, so they can approve it themselves "
            "(when that is possible: it is not when the reason is a right they lack or "
            "a kind only administrators change), or (2) you send it unchanged to an "
            f"administrator: call the tool again with `{cls.FOR_ADMINISTRATOR}: true`. "
            "Do not choose for them."
        )
