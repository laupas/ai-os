class OAuthError(RuntimeError):
    """Signing a connector in did not work, with the reason to show.

    `status`: the HTTP status the server answered with, if it answered at all."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status

    @property
    def refused(self) -> bool:
        """The server turned the request down (a wrong client secret, a refresh token
        it no longer accepts): asking again the same way gets the same answer."""
        return self.status in (400, 401)
