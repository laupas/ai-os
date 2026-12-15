import asyncio


class HeldMailReleases:
    """Held mails an administrator released, from the console to the mail
    channel, which handles them like newly arrived ones."""

    def __init__(self) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue()

    def offer(self, held_id: str) -> None:
        self._queue.put_nowait(held_id)

    async def take(self) -> str:
        return await self._queue.get()
