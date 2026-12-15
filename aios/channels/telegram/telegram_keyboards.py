from aios.entities.approvals.approval import Approval

APPROVAL = "a"
STOP = "s"


class TelegramKeyboards:
    """Inline buttons: an approval's options, and Stop under a running turn's
    status. `callback_data` may hold 64 bytes, enough for `a:<approval id>:<index>`;
    the answer itself is looked up by index, so no option text needs to fit."""

    @staticmethod
    def approval(approval: Approval) -> list[list[dict[str, str]]]:
        return [
            [{"text": option, "callback_data": f"{APPROVAL}:{approval.id}:{i}"}]
            for i, option in enumerate(approval.options)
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
