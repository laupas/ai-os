from aios.storages.sync.storage_sync_error import StorageSyncError


class TokenRejected(StorageSyncError):
    """The service answered 401: the sign-in is renewed once and the call repeated."""
