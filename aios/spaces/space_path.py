from aios.common.safe_file_name import SafeFileName
from aios.spaces.space_file_error import SpaceFileError

MAX_DEPTH = 9
"""Segments in a path: eight folders and the file."""


class SpacePath:
    """A path inside a space as people and agents give it: `/`-separated, each
    segment a safe file name (`SafeFileName`), never `..`, a leading dot or deeper
    than `MAX_DEPTH`. Answers it normalised, without leading or trailing slashes;
    `""` is the space itself."""

    @staticmethod
    def of(raw: str, root_allowed: bool = False) -> str:
        parts = [p for p in str(raw or "").replace("\\", "/").split("/") if p.strip()]
        if not parts:
            if root_allowed:
                return ""
            raise SpaceFileError("give a path inside the space")
        if len(parts) > MAX_DEPTH:
            raise SpaceFileError(f"{raw!r} is deeper than {MAX_DEPTH - 1} folders")
        try:
            return "/".join(SafeFileName.checked(p) for p in parts)
        except ValueError as exc:
            raise SpaceFileError(str(exc)) from exc

    @staticmethod
    def name(path: str) -> str:
        return path.rsplit("/", 1)[-1]

    @staticmethod
    def parent(path: str) -> str:
        return path.rsplit("/", 1)[0] if "/" in path else ""
