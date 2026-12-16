import logging
from typing import Any

from claude_agent_sdk import McpSdkServerConfig, SdkMcpTool, create_sdk_mcp_server, tool

from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.tools.tool_permits import ToolPermits

log = logging.getLogger(__name__)


class AiosToolServer:
    """Exposes the ai-os tools to the agent as one in-process MCP server.

    A call runs only with the permit `can_use_tool` granted for it (`ToolPermits`)
    when the CLI runs on a runner: that CLI is not trusted, and could otherwise send
    the call without asking. In ai-os itself the CLI is ours; a call without a
    permit there is only logged, as it would mean the SDK changed underneath.

    It is built per turn, so a tool's description and schema can be those of the
    turn's user (`AiosTool.description_for`).
    """

    SERVER_NAME = "aios"
    TOOL_PREFIX = f"mcp__{SERVER_NAME}__"

    def __init__(self, tools: list[AiosTool]) -> None:
        self._tools = tools

    def tool_names(self) -> list[str]:
        return [t.name for t in self._tools]

    def build(self, context: ToolContext, permits: ToolPermits) -> McpSdkServerConfig:
        permits.expect(self.TOOL_PREFIX)
        return create_sdk_mcp_server(
            name=self.SERVER_NAME, tools=[self._wrap(t, context, permits) for t in self._tools]
        )

    @classmethod
    def _wrap(
        cls, aios_tool: AiosTool, context: ToolContext, permits: ToolPermits
    ) -> SdkMcpTool[Any]:
        async def handler(args: dict[str, Any]) -> dict[str, Any]:
            permit = permits.take_permit(cls.TOOL_PREFIX + aios_tool.name, args)
            if permit is None:
                if context.host is not None:
                    log.warning("refused %s from a runner: not allowed first", aios_tool.name)
                    refused = "Refused: this call was not allowed."
                    return {"content": [{"type": "text", "text": refused}], "is_error": True}
                log.warning("%s ran without a permit from can_use_tool", aios_tool.name)
            call = context.model_copy(update={"agent": permit.agent if permit else None})
            try:
                text = await aios_tool.run(args, call)
                return {"content": [{"type": "text", "text": text}]}
            except ToolError as exc:
                return {"content": [{"type": "text", "text": str(exc)}], "is_error": True}
            except Exception as exc:
                log.exception("tool %s failed", aios_tool.name)
                return {
                    "content": [{"type": "text", "text": f"Tool failed: {exc}"}],
                    "is_error": True,
                }

        return tool(
            aios_tool.name,
            aios_tool.description_for(context),
            aios_tool.input_schema_for(context),
        )(handler)
