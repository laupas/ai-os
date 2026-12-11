from datetime import datetime

from aios.cleanup.cleanup_part import CleanupPart
from aios.usage.usage_log import UsageLog


class UsageCleanup(CleanupPart):
    """Deletes the usage statistics of the months that ended before `before`, as
    Delete on the Usage page does: whole months only."""

    key = "usage"

    def __init__(self, usage: UsageLog) -> None:
        self._usage = usage

    async def clean(self, before: datetime) -> None:
        await self._usage.delete_before(before.date())
