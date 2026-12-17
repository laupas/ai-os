from collections.abc import Awaitable, Callable

from aios.storages.sync.token_rejected import TokenRejected


class RetryingCall:
    """Calls a service with a sign-in's token, and once more with a renewed one when
    the service refused it (`TokenRejected`); the renewed token is kept for the
    calls after."""

    def __init__(self, token: str, renewed: Callable[[], Awaitable[str]]) -> None:
        self._token = token
        self._renewed = renewed

    async def __call__[T](self, call: Callable[[str], Awaitable[T]]) -> T:
        try:
            return await call(self._token)
        except TokenRejected:
            self._token = await self._renewed()
            return await call(self._token)
