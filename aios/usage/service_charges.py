from collections import defaultdict


class ServiceCharges:
    """What paid services cost during a turn (a picture), by conversation, until the
    turn's usage is recorded with them (`MeteredAgentEngine`). Everything happens on
    the event loop: no lock."""

    def __init__(self) -> None:
        self._pending: dict[str, dict[str, float]] = defaultdict(dict)

    def add(self, conversation_id: str, service: str, usd: float) -> None:
        if usd <= 0:
            return
        charges = self._pending[conversation_id]
        charges[service] = round(charges.get(service, 0.0) + usd, 6)

    def take(self, conversation_id: str) -> dict[str, float]:
        """The charges of the conversation's turn, which are then gone."""
        return self._pending.pop(conversation_id, {})
