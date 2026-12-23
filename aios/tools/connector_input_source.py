from abc import ABC, abstractmethod

from aios.tools.connector_input import ConnectorInput
from aios.tools.tool_context import ToolContext


class ConnectorInputSource(ABC):
    """Fetches the connector data a `run_python` script works on."""

    @abstractmethod
    async def fetch(
        self, inputs: list[ConnectorInput], context: ToolContext, max_bytes: int
    ) -> tuple[dict[str, bytes], list[str]]:
        """The files for `/in` by name, and a line per input saying what came."""
