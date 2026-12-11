import asyncio

from aios.conversations.conversation_lock_manager import ConversationLockManager


async def test_turns_of_one_conversation_run_one_after_another_and_the_lock_goes() -> None:
    locks = ConversationLockManager()
    order: list[str] = []
    release = asyncio.Event()

    async def turn(name: str, conversation: str) -> None:
        async with locks.hold(conversation):
            order.append(f"{name} in")
            if name == "first":
                await release.wait()
            order.append(f"{name} out")

    tasks = [
        asyncio.create_task(turn("first", "c1")),
        asyncio.create_task(turn("second", "c1")),
        asyncio.create_task(turn("other", "c2")),
    ]
    await asyncio.sleep(0)
    assert order == ["first in", "other in", "other out"]
    assert locks.held() == 1
    release.set()
    await asyncio.gather(*tasks)
    assert order[3:] == ["first out", "second in", "second out"]
    assert locks.held() == 0
