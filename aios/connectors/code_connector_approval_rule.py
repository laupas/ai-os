import logging
from typing import Any

from pydantic import ValidationError

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField

log = logging.getLogger(__name__)


class CodeConnectorApprovalRule(ApprovalRule):
    """Asks before the tools a code connector's manifest lists under
    `approval.always`, after asking the connector itself where it says `preflight`.

    `permissions` (global, then the calling agent's) override the manifest: `ask`
    asks for any of its tools, `allow` runs one without asking. A preflight still
    runs then, and its refusal still counts.

    A preflight that fails still asks, with the failure in the question: refusing
    would lock the tool, and saying nothing would hide that its own check broke.

    A preflight runs without any sign-in (`launch_config`): it judges the call from
    its arguments and settings, never with an account, so it cannot use or show
    the shared account's data where the call will run with the user's own.
    """

    def __init__(
        self, catalog: ConnectorCatalog, code: CodeConnectors, approvals: PermissionSettings
    ) -> None:
        self._catalog = catalog
        self._code = code
        self._approvals = approvals

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        parts = call.tool_name.split("__", 2)
        if len(parts) != 3 or parts[0] != "mcp":
            return None
        name, tool = parts[1], parts[2]
        connector = self._catalog.get(name)
        manifest = self._code.manifest_of(connector) if connector else None
        if manifest is None:
            return None
        setting = self._approvals.tool(call.agent, call.tool_name)
        asked = setting is ToolApproval.ASK or (
            setting is None and tool in manifest.approval.always
        )
        checked = tool in manifest.approval.preflight and (asked or setting is ToolApproval.ALLOW)
        if not asked and not checked:
            return None
        preview = ToolInputPreview.of(
            f"Allow {ToolInputPreview.tool_title(call.tool_name)}?", call.tool_input
        )
        if checked:
            config = self._catalog.launch_config(name)
            try:
                answer = self._code.preflight(config or {}, tool, call.tool_input)
            except Exception as exc:  # noqa: BLE001 - any failure is reported, then asked
                log.warning("preflight of %s %s failed: %s", name, tool, exc)
                failed = PreviewField(label="Its own check failed", value=str(exc))
                preview.fields.append(failed)
                # Asked because its own check failed: never skipped by a standing rule.
                return PolicyDecision.ask_about(preview).model_copy(update={"liftable": False})
            if "deny" in answer:
                return PolicyDecision.deny(str(answer["deny"]))
            return self._asked(answer, preview) if asked else None
        return PolicyDecision.ask_about(preview) if asked else None

    @staticmethod
    def _asked(answer: dict[str, Any], preview: ApprovalPreview) -> PolicyDecision:
        """The connector's own question; with its own `preview` if it gave a valid
        one, else the input laid out under its question."""
        question = str(answer["ask"])
        try:
            own = ApprovalPreview.model_validate(answer["preview"])
            return PolicyDecision.ask(question, preview=own)
        except (KeyError, ValidationError):
            laid_out = preview.model_copy(update={"title": question})
            return PolicyDecision.ask(question, preview=laid_out)
