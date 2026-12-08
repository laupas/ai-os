from typing import Any

from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval

DATA_PREFIX = "data:"


class PermissionValues:
    """Reads a `permissions` mapping, the same globally and for an agent: a key
    `data:<collection>` takes a `DataAccess`, any other key is a tool
    (`mcp__<connector>__*` for all of a connector's) and takes a `ToolApproval`."""

    @staticmethod
    def parse(raw: Any) -> dict[str, ToolApproval | DataAccess]:
        if raw is None:
            return {}
        if not isinstance(raw, dict):
            raise ValueError("permissions is a mapping of tool or data:<collection> to a value")
        parsed: dict[str, ToolApproval | DataAccess] = {}
        for key, value in raw.items():
            key = str(key)
            kind = DataAccess if PermissionValues.is_data(key) else ToolApproval
            try:
                parsed[key] = kind(str(value))
            except ValueError:
                allowed = ", ".join(v.value for v in kind)
                raise ValueError(f"{key}: {value!r} is not one of {allowed}") from None
        return parsed

    @staticmethod
    def is_data(key: str) -> bool:
        return key.startswith(DATA_PREFIX)

    @staticmethod
    def data_key(collection: str) -> str:
        return DATA_PREFIX + collection
