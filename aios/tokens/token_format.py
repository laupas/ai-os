import hashlib
import re
import secrets
import string
import zlib

from aios.entities.tokens.token_kind import TokenKind

ALPHABET = string.digits + string.ascii_letters
RANDOM_LENGTH = 43
"""Base62 characters of randomness: about 256 bits."""
CHECK_LENGTH = 6
SHAPE = re.compile(
    rf"^aios_(?P<kind>[a-z]+)_(?P<random>[0-9A-Za-z]{{{RANDOM_LENGTH}}})"
    rf"(?P<check>[0-9A-Za-z]{{{CHECK_LENGTH}}})$"
)


class TokenFormat:
    """What every token of ai-os looks like: `aios_<kind>_<random><check>`, after
    GitHub's. The prefix makes a leaked token recognisable to a secret scanner and
    says in a log what it was; the check (CRC32 of the rest, in base62) lets a typo
    or a guess be turned away without looking anything up. Only the SHA-256 is
    ever stored (`hash`)."""

    @staticmethod
    def new(kind: TokenKind) -> str:
        head = f"aios_{kind.value}_" + "".join(
            secrets.choice(ALPHABET) for _ in range(RANDOM_LENGTH)
        )
        return head + TokenFormat._check(head)

    @staticmethod
    def kind_of(token: str) -> TokenKind | None:
        """The token's kind if it is well formed and its check holds; None otherwise."""
        match = SHAPE.match(token)
        if match is None:
            return None
        try:
            kind = TokenKind(match.group("kind"))
        except ValueError:
            return None
        head = token[:-CHECK_LENGTH]
        return (
            kind if secrets.compare_digest(match.group("check"), TokenFormat._check(head)) else None
        )

    @staticmethod
    def hash(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    @staticmethod
    def _check(head: str) -> str:
        value = zlib.crc32(head.encode())
        digits = []
        for _ in range(CHECK_LENGTH):
            value, digit = divmod(value, len(ALPHABET))
            digits.append(ALPHABET[digit])
        return "".join(reversed(digits))
