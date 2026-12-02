from aios.entities.usage.turn_metrics import TurnMetrics


class TurnFailedError(RuntimeError):
    """Claude ended the turn with an error. It may still have used tokens."""

    def __init__(self, message: str, metrics: TurnMetrics | None = None) -> None:
        super().__init__(message)
        self.metrics = metrics
