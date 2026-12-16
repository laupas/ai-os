class StorageFileError(Exception):
    """A file operation in a storage that is refused: its message says why, for the
    person or agent that asked."""
