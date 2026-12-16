from aios.storages.sync.sync_provider import SyncProvider


class SyncProviders:
    """Which service a folder's address belongs to."""

    def __init__(self, providers: list[SyncProvider]) -> None:
        self._providers = providers

    def all(self) -> list[SyncProvider]:
        return list(self._providers)

    def for_url(self, url: str) -> SyncProvider | None:
        return next((p for p in self._providers if p.matches(url)), None)
