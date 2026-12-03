from pydantic import BaseModel

from aios.store.store_ref import StoreRef


class StoreUpdate(BaseModel):
    """An installed item whose source offers a newer version."""

    ref: StoreRef
    """By the id it has here, a connector copy's own name included."""
    title: str
    installed: str | None
    latest: str
    source: str
    source_name: str = ""
    code: bool = False
    """A code connector: its update brings a program that runs on this server."""
