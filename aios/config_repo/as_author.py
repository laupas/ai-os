import asyncio
from collections.abc import Awaitable, Callable
from typing import TypeVar

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor

T = TypeVar("T")


class AsAuthor:
    """Runs some work with `author` as the author of its commits and audit entries
    (`CurrentAuthor`), in a task of its own, so the caller's author is left as it
    was: an answer from a chat button is the approver's, not ai-os's."""

    @staticmethod
    async def run(author: ChangeAuthor, work: Callable[[], Awaitable[T]]) -> T:
        async def authored() -> T:
            CurrentAuthor.set(author)
            return await work()

        return await asyncio.create_task(authored())
