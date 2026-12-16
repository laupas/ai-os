import re
from collections.abc import Callable

REDACTED = "[redacted]"

_LABELS = (
    r"password|passwort|passwd|pwd|kennwort|pin|passcode|token|secret|"
    r"api[ _-]?key|access[ _-]?key|secret[ _-]?key|client[ _-]?secret|private[ _-]?key"
)
_TRAILING = ".,;:!?)]}\"'"


def _always(_: str) -> bool:
    return True


def _secret_like(match: str) -> bool:
    """A labelled value (`password: …`) that looks like one rather than a word:
    with a digit or a symbol in it, or long and in mixed case."""
    value = match.split()[-1].split("=")[-1].split(":")[-1].rstrip(_TRAILING)
    if len(value) < 4:
        return False
    if any(c.isdigit() for c in value) or any(not c.isalnum() for c in value):
        return True
    return len(value) >= 10 and value.lower() != value and value.upper() != value


def _luhn(match: str) -> bool:
    digits = [int(c) for c in match if c.isdigit()]
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, digit in enumerate(reversed(digits)):
        if i % 2 == 1:
            digit *= 2
            if digit > 9:
                digit -= 9
        total += digit
    return total % 10 == 0


def _iban(match: str) -> bool:
    compact = re.sub(r"\s", "", match).upper()
    if not 15 <= len(compact) <= 34:
        return False
    moved = compact[4:] + compact[:4]
    number = "".join(str(int(c, 36)) for c in moved)
    return int(number) % 97 == 1


class SecretScanner:
    """Finds credentials in free text by what they look like: keys and tokens with a
    known shape, a value written after `password:` or `token =`, private keys, IBANs
    and card numbers (checked by their check digits, so an ordinary long number is
    not one), and one-time codes. `SecretExtractor` looks at the names of settings;
    this looks at values, for text that has no names, such as a conversation.

    It errs on the side of finding: what it finds is redacted or refused, never
    stored, and a false find costs only a memory not kept."""

    _PATTERNS: tuple[tuple[str, re.Pattern[str], Callable[[str], bool]], ...] = (
        (
            "private key",
            re.compile(
                r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|$)"
            ),
            _always,
        ),
        ("AWS key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), _always),
        ("API key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}"), _always),
        (
            "GitHub token",
            re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})"),
            _always,
        ),
        ("Slack token", re.compile(r"\bxox[abposr]-[A-Za-z0-9-]{10,}"), _always),
        ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}"), _always),
        (
            "token",
            re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"),
            _always,
        ),
        ("bearer token", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{16,}"), _always),
        (
            "password",
            re.compile(rf"(?i)\b(?:{_LABELS})\b\s*(?:is|ist|lautet|:|=)\s*\S+"),
            _secret_like,
        ),
        (
            "one-time code",
            re.compile(
                r"(?i)\b(?:otp|2fa|tan|mfa|verification code|security code|"
                r"bestätigungscode|sicherheitscode|einmalcode|code)\b\D{0,20}\b\d{6,8}\b"
            ),
            _always,
        ),
        ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]){11,30}\b"), _iban),
        ("card number", re.compile(r"\b\d(?:[ -]?\d){12,18}\b"), _luhn),
    )

    def find(self, text: str | None) -> list[str]:
        """What kinds of credentials `text` holds, each once; empty when none."""
        found: list[str] = []
        for name, _, _ in self._matches(text or ""):
            if name not in found:
                found.append(name)
        return found

    def redact(self, text: str) -> str:
        """`text` with every credential replaced by `[redacted]`."""
        spans = sorted({(start, end) for _, start, end in self._matches(text)})
        out: list[str] = []
        position = 0
        for start, end in spans:
            if start < position:
                if end > position:
                    position = end
                continue
            out.append(text[position:start])
            out.append(REDACTED)
            position = end
        out.append(text[position:])
        return "".join(out)

    def _matches(self, text: str) -> list[tuple[str, int, int]]:
        hits = []
        for name, pattern, check in self._PATTERNS:
            for match in pattern.finditer(text):
                if check(match.group(0)):
                    hits.append((name, match.start(), match.end()))
        return hits
