import asyncio
import logging

from aios.audit.audit_trail import AuditTrail
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.audit.audit_action import AuditAction

log = logging.getLogger(__name__)


class AllowRuleUses:
    """Records in the audit trail every question a standing rule skipped, so each
    call it let through can be traced to the rule and its author. The policy decides
    synchronously; the record is written in the background."""

    AREA = "approval-rules"

    def __init__(self, trail: AuditTrail) -> None:
        self._trail = trail
        self._tasks: set[asyncio.Task[None]] = set()

    def note(self, rule: AllowRule, tool_name: str, user_name: str) -> None:
        detail = (
            f"skipped the question for {tool_name} ({user_name}), as {rule.author_name} allowed"
        )
        try:
            task = asyncio.get_running_loop().create_task(self._record(rule, detail))
        except RuntimeError:  # no loop: a synchronous caller (a test)
            return
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _record(self, rule: AllowRule, detail: str) -> None:
        try:
            await self._trail.record(self.AREA, rule.id, AuditAction.PERFORMED, detail=detail)
        except Exception:
            log.exception("could not record the use of rule %s", rule.id)

    async def settled(self) -> None:
        """Waits for the records still being written (tests, shutdown)."""
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)
