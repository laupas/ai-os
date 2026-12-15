import asyncio


class InboundMailQueue:
    """The ids of mails Resend announced, from the webhook route to the mail
    channel, which fetches and handles them one after the other. Bounded, so a
    flood of announcements cannot fill the memory: past the bound the route
    refuses them and Resend tries again later."""

    def __init__(self, size: int = 500) -> None:
        self._queue: asyncio.Queue[str] = asyncio.Queue(size)

    def offer(self, email_id: str) -> bool:
        try:
            self._queue.put_nowait(email_id)
        except asyncio.QueueFull:
            return False
        return True

    async def take(self) -> str:
        return await self._queue.get()
