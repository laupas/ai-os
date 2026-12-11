from datetime import datetime

from aios.audit.audit_trail import LOG_NAME
from aios.cleanup.cleanup_part import CleanupPart
from aios.storage.append_log import AppendLog


class AuditCleanup(CleanupPart):
    """Deletes the audit trail's entries from before `before`. The configuration
    repository's history, which the trail shows too, is not touched."""

    key = "audit"

    def __init__(self, log: AppendLog) -> None:
        self._log = log

    async def clean(self, before: datetime) -> int:
        def old(record: dict) -> bool:
            try:
                return datetime.fromisoformat(record["at"]) < before
            except (KeyError, TypeError, ValueError):
                return False

        return len(await self._log.remove_where(LOG_NAME, old))
