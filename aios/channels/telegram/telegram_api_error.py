class TelegramApiError(Exception):
    """The Bot API refused a call: its error code and description (never the token)."""

    def __init__(self, code: int, description: str) -> None:
        super().__init__(f"{code}: {description}")
        self.code = code
        self.description = description
