import json
from typing import Any

from aios.tools.tool_permit import ToolPermit


class ToolPermits:
    """The calls `can_use_tool` allowed in one turn that are still to run here.

    The CLI asks `can_use_tool` and then sends the call to the in-process tool
    server, but nothing in the SDK ties the two together: a CLI that skips the
    question (one on a runner, which ai-os does not trust) could call a tool
    directly. So the gate grants a permit for each call it allows, and the tool
    server runs a call only by taking the permit for that very tool and input.

    Only servers that run here and check permits take them: ai-os's own tools
    and the connectors relayed to a runner (`ConnectorRelay`). Each says so with
    `expect`; a call to any other tool gets no permit, since none would be taken.

    A permit carries the agent that made the call, so a tool that needs to know
    (`propose_skill`) learns it from the policy, never from its input.
    """

    def __init__(self) -> None:
        self._open: dict[tuple[str, str], list[ToolPermit]] = {}
        self._prefixes: set[str] = set()

    def expect(self, prefix: str) -> None:
        """Calls to tools whose names start with `prefix` will take permits."""
        self._prefixes.add(prefix)

    def grant(self, tool_name: str, tool_input: dict[str, Any], agent: str | None = None) -> None:
        if any(tool_name.startswith(p) for p in self._prefixes):
            key = self._key(tool_name, tool_input)
            self._open.setdefault(key, []).append(ToolPermit(agent=agent))

    def take(self, tool_name: str, tool_input: dict[str, Any]) -> bool:
        """Whether a call was allowed; using up its permit."""
        return self.take_permit(tool_name, tool_input) is not None

    def take_permit(self, tool_name: str, tool_input: dict[str, Any]) -> ToolPermit | None:
        """The permit for a call, used up; None when it was not allowed. Equal calls
        are taken in the order they were allowed."""
        key = self._key(tool_name, tool_input)
        waiting = self._open.get(key)
        if not waiting:
            return None
        permit = waiting.pop(0)
        if not waiting:
            del self._open[key]
        return permit

    @staticmethod
    def _key(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
        return tool_name, json.dumps(tool_input, sort_keys=True, ensure_ascii=False, default=str)
