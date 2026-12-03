from aios.store.store_update_notifier import StoreUpdateNotifier


class RecordingStoreUpdateNotifier(StoreUpdateNotifier):
    """Keeps what the Store check would have told the owners."""

    def __init__(self) -> None:
        self.sent: list[str] = []

    async def notify(self, text: str) -> None:
        self.sent.append(text)
