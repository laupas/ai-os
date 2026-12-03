from enum import StrEnum


class StoreUpdateMode(StrEnum):
    """What the scheduled Store check does with an update it finds."""

    NOTIFY = "notify"
    """Tell the owners; an administrator updates from the console."""
    UPDATE = "update"
    """Install it, then tell the owners what was installed."""
