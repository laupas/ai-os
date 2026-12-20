from contextlib import nullcontext
from typing import Any

from claude_agent_sdk import (
    CanUseTool,
    PermissionResultAllow,
    PermissionResultDeny,
    ToolPermissionContext,
)

from aios.agents.agent_tracker import AgentTracker
from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.approval_service import ApprovalService
from aios.approvals.host_access_rule import READ_TOOLS, WRITE_TOOLS
from aios.approvals.host_paths import HostPaths
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.conversations.conversation_file_error import ConversationFileError
from aios.conversations.conversation_files import ConversationFiles
from aios.engine.turn_deadline import TurnDeadline
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.tool_context import ToolContext
from aios.tools.tool_permits import ToolPermits

YES, NO = "Yes", "No"


class ToolPermissionGate:
    """The SDK's `can_use_tool` hook: every tool call is decided here, in code.

    No tool is pre-allowed in the SDK options, so nothing bypasses this. The tracker
    names the agent making the call, so the policy can hold it to its grants. While
    a human is asked, the turn's deadline stands still.

    On a runner (`context.host`), the paths of the file tools are first resolved
    there, and the call goes on with the resolved path, so a symlink cannot lead
    a tool somewhere the rules did not look. A search without a path gets the
    run's own folder.

    Every ai-os tool call it allows gets a permit (`ToolPermits`), which the tool
    server takes before running it.

    A connector call it allows that names a file of the conversation
    (`ConversationFiles`) goes on with the file in its place. Policy and approver see
    the reference; the permit is for what the connector gets.
    """

    def __init__(
        self,
        policy: ApprovalPolicy,
        approvals: ApprovalService,
        files: ConversationFiles | None = None,
    ) -> None:
        self._policy = policy
        self._approvals = approvals
        self._files = files

    def for_context(
        self,
        context: ToolContext,
        tracker: AgentTracker,
        permits: ToolPermits,
        deadline: TurnDeadline | None = None,
        paths: HostPaths | None = None,
    ) -> CanUseTool:
        async def allow(
            tool_name: str, tool_input: dict[str, Any], agent: str | None
        ) -> PermissionResultAllow | PermissionResultDeny:
            if self._files is not None and self._is_connector(tool_name):
                try:
                    tool_input = await self._files.fill(context.conversation_id, tool_input)
                except ConversationFileError as exc:
                    return PermissionResultDeny(message=str(exc))
            permits.grant(tool_name, tool_input, agent)  # kept only where one is taken
            return PermissionResultAllow(updated_input=tool_input)

        async def check(
            tool_name: str, tool_input: dict[str, Any], permission: ToolPermissionContext
        ) -> PermissionResultAllow | PermissionResultDeny:
            if context.host is not None:
                try:
                    tool_input = await self._resolved(tool_name, tool_input, context, paths)
                except Exception as exc:
                    return PermissionResultDeny(message=f"Could not check the path: {exc}")
            agent = tracker.name_of(permission.agent_id)
            decision = self._policy.evaluate(
                ToolCall(
                    tool_name=tool_name,
                    tool_input=tool_input,
                    user=context.user,
                    conversation_id=context.conversation_id,
                    agent=agent,
                    host=context.host,
                )
            )
            if decision.verdict is PolicyVerdict.ALLOW:
                return await allow(tool_name, tool_input, agent)
            if decision.verdict is PolicyVerdict.DENY:
                return PermissionResultDeny(message=decision.reason)
            # Waiting for a human: the clock stands still and the slot goes to
            # another turn; it is taken back before the clock runs again.
            async with (
                deadline.waiting() if deadline is not None else nullcontext(),
                context.slot.lend() if context.slot is not None else nullcontext(),
            ):
                answer = await self._approvals.request(
                    context.conversation_id,
                    context.binding,
                    decision.question,
                    [YES, NO],
                    decision.approver_permission,
                    preview=decision.preview,
                    change=decision.change,
                    call=decision.call,
                    requester_id=context.user.id,
                )
            if answer == YES:
                return await allow(tool_name, tool_input, agent)
            reason = (
                "The user declined." if answer else "Nobody approved in time, so it was not done."
            )
            return PermissionResultDeny(message=reason)

        return check

    @staticmethod
    def _is_connector(tool_name: str) -> bool:
        return tool_name.startswith("mcp__") and not tool_name.startswith(
            AiosToolServer.TOOL_PREFIX
        )

    @staticmethod
    async def _resolved(
        tool_name: str, tool_input: dict[str, Any], context: ToolContext, paths: HostPaths | None
    ) -> dict[str, Any]:
        key = READ_TOOLS.get(tool_name) or WRITE_TOOLS.get(tool_name)
        if key is None or context.host is None:
            return tool_input
        path = tool_input.get(key)
        if path is None and tool_name in {"Grep", "Glob"}:
            return {**tool_input, key: context.host.workdir}
        if not isinstance(path, str) or not path.startswith("/") or paths is None:
            return tool_input
        (real,) = await paths.resolve([path])
        return {**tool_input, key: real}
