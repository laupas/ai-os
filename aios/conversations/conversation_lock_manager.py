import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class ConversationLockManager:
    """One lock per conversation, so its turns run one after another. A lock lives
    only while a turn holds it or waits for it, so the map does not grow with every
    conversation there ever was."""

    def __init__(self) -> None:
        self._locks: dict[str, tuple[asyncio.Lock, int]] = {}

    @asynccontextmanager
    async def hold(self, conversation_id: str) -> AsyncIterator[None]:
        lock, users = self._locks.get(conversation_id, (asyncio.Lock(), 0))
        self._locks[conversation_id] = (lock, users + 1)
        try:
            async with lock:
                yield
        finally:
            lock, users = self._locks[conversation_id]
            if users <= 1:
                del self._locks[conversation_id]
            else:
                self._locks[conversation_id] = (lock, users - 1)

    def held(self) -> int:
        """Conversations with a turn running or waiting."""
        return len(self._locks)
