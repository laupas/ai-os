from typing import Any

from pydantic import BaseModel


class StoreMergeResult(BaseModel):
    """An item's document with both sides' changes, and the fields where they clash."""

    document: dict[str, Any]
    conflicts: list[str] = []
