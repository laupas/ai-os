from enum import StrEnum


class TriggerRunStart(StrEnum):
    """What started a trigger's run."""

    SCHEDULE = "schedule"
    """Its cron time or its once-time came."""
    WEBHOOK = "webhook"
    """A program called its webhook."""
    CONSOLE = "console"
    """Somebody pressed Run now in the console."""
