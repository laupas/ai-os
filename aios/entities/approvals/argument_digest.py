import hashlib
import json
from typing import Any

PREFIX = "sha256:"


class ArgumentDigest:
    """A call's arguments as a standing rule keeps them: a digest, never the value.
    The rules live in the configuration repository, whose history keeps whatever
    was committed, and an argument may be a message's text or a token."""

    WHOLE = "*"
    """The key under which an exact rule keeps the digest of the whole input."""

    @staticmethod
    def of(value: Any) -> str:
        text = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
        return PREFIX + hashlib.sha256(text.encode()).hexdigest()

    @staticmethod
    def same(kept: Any, value: Any) -> bool:
        """Whether `value` is what was kept: by its digest, or, for a rule written
        before digests, as it is."""
        if isinstance(kept, str) and kept.startswith(PREFIX):
            return kept == ArgumentDigest.of(value)
        return bool(kept == value)
