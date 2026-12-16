from aios.spaces.sync.space_sync_error import SpaceSyncError


class TokenRejected(SpaceSyncError):
    """The service answered 401: the sign-in is renewed once and the call repeated."""
