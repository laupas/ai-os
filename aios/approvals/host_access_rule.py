import posixpath

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection
from aios.entities.runners.host_access import HostAccess

READ_TOOLS = {"Read": "file_path", "Grep": "path", "Glob": "path"}
WRITE_TOOLS = {"Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path"}


class HostAccessRule(ApprovalRule):
    """Holds a turn on a runner to its `HostScope`: the file tools to the folders
    its access reaches, Bash to where it is offered, and asked before each command
    unless the agent's approvals say `allow`.

    Paths arrive resolved on the runner (`ToolPermissionGate` with `HostPaths`);
    they are only normalised here, since this machine is not the runner's. Turns
    in ai-os itself are left to `FileAccessRule`.
    """

    def __init__(self, approvals: PermissionSettings) -> None:
        self._approvals = approvals

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        host = call.host
        if host is None:
            return None
        if call.tool_name == "Bash":
            return self._bash(call)
        if host.access is HostAccess.FULL:
            return None
        if call.tool_name in WRITE_TOOLS:
            path = call.tool_input.get(WRITE_TOOLS[call.tool_name])
            return self._check(path, host.writable(), "write")
        if call.tool_name in READ_TOOLS:
            if call.tool_name == "Glob":
                pattern = str(call.tool_input.get("pattern", ""))
                if ".." in pattern.split("/") or pattern.startswith("/"):
                    return PolicyDecision.deny("Give Glob a relative pattern inside its path.")
            path = call.tool_input.get(READ_TOOLS[call.tool_name])
            return self._check(path, host.readable(), "read")
        return None

    def _bash(self, call: ToolCall) -> PolicyDecision | None:
        host = call.host
        assert host is not None
        if not host.shell:
            return PolicyDecision.deny(f"Bash is not available on the runner {host.runner}.")
        if host.access.sandboxed and call.tool_input.get("dangerouslyDisableSandbox"):
            return PolicyDecision.deny("Commands on this runner run only in the sandbox.")
        if self._approvals.tool(call.agent, "Bash") is ToolApproval.ALLOW:
            return None
        command = str(call.tool_input.get("command", ""))
        about = str(call.tool_input.get("description", ""))
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Allow Bash on {host.runner}?",
                fields=[PreviewField(label="What", value=about)] if about else [],
                sections=[PreviewSection(format=PreviewFormat.CODE, body=command)],
            )
        )

    @staticmethod
    def _check(path: object, roots: list[str], action: str) -> PolicyDecision | None:
        if not isinstance(path, str) or not path.startswith("/"):
            return PolicyDecision.deny(f"Use an absolute path inside: {', '.join(roots)}.")
        real = posixpath.normpath(path)
        for root in roots:
            root = posixpath.normpath(root)
            if real == root or real.startswith(root.rstrip("/") + "/"):
                return None
        return PolicyDecision.deny(f"{path} is outside the folders this agent may {action}.")
