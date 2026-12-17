import re
import unicodedata

# A name, not a path: no separators, no leading dot, nothing a shell or a link mangles.
SAFE = re.compile(r"^[^/\\\x00-\x1f\x7f]{1,200}$")


class SafeFileName:
    """One segment of a path that people or agents choose: normalised to NFC,
    without separators, control characters or a leading dot."""

    @staticmethod
    def checked(name: str) -> str:
        """The name normalised; `ValueError` when it cannot be a file name."""
        name = unicodedata.normalize("NFC", name.strip())
        if not SAFE.match(name) or name.startswith(".") or name in ("..", "."):
            raise ValueError(f"not a file name: {name!r}")
        return name
