import json
from typing import Any

from mcp import types

from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.approval_service import ApprovalService
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.tools.connector_input import ConnectorInput
from aios.tools.connector_input_source import ConnectorInputSource
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

YES, NO = "Yes", "No"


class ConnectorInputFetcher(ConnectorInputSource):
    """Fetches the connector data a `run_python` script works on, as the agent
    would have called the tools itself: each call is decided by the approval policy
    for that agent and user (its grants, `deny`, `ask`), and a connector is reached
    as in the turn (`ConnectorCatalog.server_config`, with the user's own sign-in
    where it is `per_user`). A question is asked once per input, before its first
    page; a No stops the run.

    The results go to the script, never through the model, so a large result costs
    no tokens; only what the script prints comes back."""

    def __init__(
        self,
        catalog: ConnectorCatalog,
        opener: ConnectorClientOpener,
        policy: ApprovalPolicy,
        approvals: ApprovalService,
    ) -> None:
        self._catalog = catalog
        self._opener = opener
        self._policy = policy
        self._approvals = approvals

    async def fetch(
        self, inputs: list[ConnectorInput], context: ToolContext, max_bytes: int
    ) -> tuple[dict[str, bytes], list[str]]:
        """The files for `/in` by name, and a line per input saying what came."""
        files: dict[str, bytes] = {}
        lines: list[str] = []
        used = 0
        for given in inputs:
            pages = await self._pages(given, context, max_bytes - used)
            data = json.dumps(pages, ensure_ascii=False).encode()
            used += len(data)
            if used > max_bytes:
                raise ToolError(
                    f"The inputs add up to more than {max_bytes // 1024**2} MB "
                    f"(at {given.name}); fetch less, e.g. a shorter period."
                )
            files[f"{given.name}.json"] = data
            lines.append(f"/in/{given.name}.json: {len(pages)} page(s), {len(data):,} bytes")
        return files, lines

    async def _pages(self, given: ConnectorInput, context: ToolContext, room: int) -> list[Any]:
        if not context.agent:
            raise ToolError("Connector data can only be fetched for a named agent.")
        await self._allow(given, context)
        server = self._catalog.server_config(given.connector, context.user)
        if server is None:
            raise ToolError(
                f"{given.connector} is not available for {context.user.name} "
                "(off, or not signed in)."
            )
        arguments = dict(given.arguments)
        pages: list[Any] = []
        size = 0
        async with self._opener.open(server) as session:
            while True:
                result = await session.call_tool(given.tool, arguments)
                page = self._value(result, given)
                pages.append(page)
                size += len(json.dumps(page, ensure_ascii=False))
                if size > room:
                    break  # `fetch` says so
                following = (
                    page.get(given.pages.next) if given.pages and isinstance(page, dict) else None
                )
                if following in (
                    None,
                    "",
                    arguments.get(given.pages.argument if given.pages else ""),
                ):
                    break
                if given.pages and len(pages) >= given.pages.max:
                    raise ToolError(
                        f"{given.name}: more than {given.pages.max} pages; narrow it, "
                        "or raise pages.max."
                    )
                arguments[given.pages.argument] = following  # type: ignore[union-attr]
        return pages

    async def _allow(self, given: ConnectorInput, context: ToolContext) -> None:
        decision = self._policy.evaluate(
            ToolCall(
                tool_name=f"mcp__{given.connector}__{given.tool}",
                tool_input=given.arguments,
                user=context.user,
                conversation_id=context.conversation_id,
                agent=context.agent,
                host=context.host,
            )
        )
        if decision.verdict is PolicyVerdict.ALLOW:
            return
        if decision.verdict is PolicyVerdict.DENY:
            raise ToolError(f"{given.name}: {decision.reason or 'not allowed'}")
        answer = await self._approvals.request(
            context.conversation_id,
            context.binding,
            f"For a Python script: {decision.question}",
            [YES, NO],
            decision.approver_permission,
            preview=decision.preview,
            change=decision.change,
            call=decision.call,
            requester_id=context.user.id,
        )
        if answer != YES:
            raise ToolError(f"{given.name}: not approved, so the script did not run.")

    @staticmethod
    def _value(result: types.CallToolResult, given: ConnectorInput) -> Any:
        """The tool's answer as data: its structured content, or its text, read as
        JSON where it is JSON."""
        text = "\n".join(c.text for c in result.content if isinstance(c, types.TextContent))
        if result.is_error:
            raise ToolError(f"{given.name}: {given.connector} answered with an error: {text[:500]}")
        if isinstance(result.structured_content, dict):
            return result.structured_content
        try:
            return json.loads(text)
        except ValueError:
            return text
