class StorageSyncError(Exception):
    """A sync that cannot run, or a file it cannot fetch: the message says why, for
    the trigger's run and the storage's page."""

    def __init__(self, message: str, busy: bool = False) -> None:
        super().__init__(message)
        self.busy = busy
        """Another run of the same storage is still going: this one is skipped."""
