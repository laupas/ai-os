from aios.approvals.allow_offer import AllowOffer
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch

APPROVAL = "a"
ALLOW = "r"
BATCH = "b"
STOP = "s"
APPROVE_ALL = "a"
REVIEW = "r"
_SCOPES = {"e": AllowScope.EXACT, "p": AllowScope.PATTERN, "t": AllowScope.TOOL}


class TelegramKeyboards:
    """Inline buttons: an approval's options (and "allow from now on" where it is
    offered), "approve all / review each" for a batch, and Stop under a running
    turn's status. `callback_data` may hold 64 bytes, enough for
    `a:<approval id>:<index>`, `r:<approval id>:<scope>` and `b:<batch id>:<a|r>`;
    the answer itself is looked up by index, so no option text needs to fit."""

    @staticmethod
    def approval(approval: Approval) -> list[list[dict[str, str]]]:
        rows = [
            [{"text": option, "callback_data": f"{APPROVAL}:{approval.id}:{i}"}]
            for i, option in enumerate(approval.options)
        ]
        letters = {scope: letter for letter, scope in _SCOPES.items()}
        rows += [
            [
                {
                    "text": AllowOffer.label(approval, scope),
                    "callback_data": f"{ALLOW}:{approval.id}:{letters[scope]}",
                }
            ]
            for scope in AllowOffer.buttons(approval)
        ]
        return rows

    @staticmethod
    def batch(batch: ApprovalBatch, count: int) -> list[list[dict[str, str]]]:
        return [
            [
                {
                    "text": f"Approve all ({count})",
                    "callback_data": f"{BATCH}:{batch.id}:{APPROVE_ALL}",
                }
            ],
            [{"text": "Review each", "callback_data": f"{BATCH}:{batch.id}:{REVIEW}"}],
        ]

    @staticmethod
    def stop() -> list[list[dict[str, str]]]:
        return [[{"text": "⏹ Stop", "callback_data": STOP}]]

    @staticmethod
    def read(data: str) -> tuple[str, str, int] | None:
        """`(kind, approval id, option index)`; for Stop the last two are empty."""
        if data == STOP:
            return STOP, "", -1
        kind, _, rest = data.partition(":")
        approval_id, _, index = rest.partition(":")
        if kind != APPROVAL or not approval_id or not index.isdigit():
            return None
        return APPROVAL, approval_id, int(index)

    @staticmethod
    def read_allow(data: str) -> tuple[str, AllowScope] | None:
        """`(approval id, scope)` of an "allow from now on" button."""
        kind, _, rest = data.partition(":")
        approval_id, _, letter = rest.partition(":")
        if kind != ALLOW or not approval_id or letter not in _SCOPES:
            return None
        return approval_id, _SCOPES[letter]

    @staticmethod
    def read_batch(data: str) -> tuple[str, bool] | None:
        """`(batch id, approve all)` of a batch's button; False: review each."""
        kind, _, rest = data.partition(":")
        batch_id, _, choice = rest.partition(":")
        if kind != BATCH or not batch_id or choice not in {APPROVE_ALL, REVIEW}:
            return None
        return batch_id, choice == APPROVE_ALL
