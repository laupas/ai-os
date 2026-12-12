import json
from collections import Counter
from typing import Any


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
    """

    def __init__(self) -> None:
        self._open: Counter[tuple[str, str]] = Counter()
        self._prefixes: set[str] = set()

    def expect(self, prefix: str) -> None:
        """Calls to tools whose names start with `prefix` will take permits."""
        self._prefixes.add(prefix)

    def grant(self, tool_name: str, tool_input: dict[str, Any]) -> None:
        if any(tool_name.startswith(p) for p in self._prefixes):
            self._open[self._key(tool_name, tool_input)] += 1

    def take(self, tool_name: str, tool_input: dict[str, Any]) -> bool:
        """Whether a call was allowed; using up its permit."""
        key = self._key(tool_name, tool_input)
        if self._open[key] <= 0:
            return False
        self._open[key] -= 1
        if not self._open[key]:
            del self._open[key]
        return True

    @staticmethod
    def _key(tool_name: str, tool_input: dict[str, Any]) -> tuple[str, str]:
        return tool_name, json.dumps(tool_input, sort_keys=True, ensure_ascii=False, default=str)
