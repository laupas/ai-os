from aios.tools.connector_input import ConnectorInput
from aios.tools.connector_input_source import ConnectorInputSource
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class ConnectorInputSlot(ConnectorInputSource):
    """Stands in for the `ConnectorInputFetcher` until it is connected at start
    (`ConnectorInputBinding`): the tools are built before the connector catalog and
    the approval policy, which both need the tools."""

    def __init__(self) -> None:
        self._target: ConnectorInputSource | None = None

    def connect(self, target: ConnectorInputSource) -> None:
        self._target = target

    async def fetch(
        self, inputs: list[ConnectorInput], context: ToolContext, max_bytes: int
    ) -> tuple[dict[str, bytes], list[str]]:
        if not inputs:
            return {}, []
        if self._target is None:
            raise ToolError("fetching connector data is not ready yet")
        return await self._target.fetch(inputs, context, max_bytes)
