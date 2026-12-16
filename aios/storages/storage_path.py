from aios.common.safe_file_name import SafeFileName
from aios.storages.storage_file_error import StorageFileError

MAX_DEPTH = 9
"""Segments in a path: eight folders and the file."""


class StoragePath:
    """A path inside a storage as people and agents give it: `/`-separated, each
    segment a safe file name (`SafeFileName`), never `..`, a leading dot or deeper
    than `MAX_DEPTH`. Answers it normalised, without leading or trailing slashes;
    `""` is the storage itself."""

    @staticmethod
    def of(raw: str, root_allowed: bool = False) -> str:
        parts = [p for p in str(raw or "").replace("\\", "/").split("/") if p.strip()]
        if not parts:
            if root_allowed:
                return ""
            raise StorageFileError("give a path inside the storage")
        if len(parts) > MAX_DEPTH:
            raise StorageFileError(f"{raw!r} is deeper than {MAX_DEPTH - 1} folders")
        try:
            return "/".join(SafeFileName.checked(p) for p in parts)
        except ValueError as exc:
            raise StorageFileError(str(exc)) from exc

    @staticmethod
    def name(path: str) -> str:
        return path.rsplit("/", 1)[-1]

    @staticmethod
    def parent(path: str) -> str:
        return path.rsplit("/", 1)[0] if "/" in path else ""
