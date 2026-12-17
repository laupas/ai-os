from typing import Any

from pydantic import BaseModel


class StoreHistoryEntry(BaseModel):
    """One version an item was shipped as, with its whole document."""

    version: str
    document: dict[str, Any]
