from aios.entities.users.user import User
from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.sync_provider import SyncProvider


class FakeTokenSource:
    """Hands out `token` for users in `signed_in`, and `renewed` once renewed."""

    def __init__(self) -> None:
        self.signed_in = {"alice"}
        self.token_value = "good"
        self.renewed_value = "good"
        self.renewals = 0

    def problem(self, connector: str, provider: SyncProvider) -> str | None:
        return None if connector in ("sharepoint", "google-drive") else f"no {connector}"

    def usable(self, providers: list[SyncProvider]) -> list[str]:
        return ["google-drive", "sharepoint"]

    def candidates(self, provider: SyncProvider) -> list[str]:
        return ["sharepoint"] if provider.label == "SharePoint" else ["google-drive"]

    async def token(
        self, connector: str, user: User, provider: SyncProvider, renew: bool = False
    ) -> str:
        if user.id not in self.signed_in:
            raise StorageSyncError(f"{user.name} has no working sign-in to {connector}")
        if renew:
            self.renewals += 1
            return self.renewed_value
        return self.token_value
