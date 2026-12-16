from aios.engine.turn_failed_error import TurnFailedError


class TurnRefusedError(TurnFailedError):
    """A turn ai-os would not start, Claude never asked. `reply` is written for the
    person who asked, in their language, and goes to the channel as it is."""

    def __init__(self, reply: str) -> None:
        super().__init__(reply)
        self.reply = reply
