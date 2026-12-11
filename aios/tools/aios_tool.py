from abc import ABC, abstractmethod
from typing import Any

from aios.tools.tool_context import ToolContext


class AiosTool(ABC):
    """A capability ai-os offers its agents. Approval is decided before `run`, by
    the approval policy; a tool only does its job."""

    @property
    @abstractmethod
    def name(self) -> str: ...

    @property
    @abstractmethod
    def description(self) -> str: ...

    @property
    @abstractmethod
    def input_schema(self) -> dict[str, Any]:
        """JSON schema of the arguments."""

    def description_for(self, context: ToolContext) -> str:
        """The description a turn sees; a tool whose text depends on the turn's user
        overrides it."""
        return self.description

    def input_schema_for(self, context: ToolContext) -> dict[str, Any]:
        """The schema a turn sees; a tool whose choices depend on the turn's user
        overrides it."""
        return self.input_schema

    @abstractmethod
    async def run(self, args: dict[str, Any], context: ToolContext) -> str: ...
