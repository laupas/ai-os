import re

from aios.skill_proposals.proposal_check import ProposalCheck

_KNOWN = (
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),  # Anthropic
    re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}"),  # OpenAI and alike
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}|\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{10,}"),  # Slack
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),  # AWS
    re.compile(r"\bAIza[0-9A-Za-z_\-]{35}"),  # Google
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}"),  # JWT
)
# `api_key: abc123…`, `password = "…"`: a secret word ending a name, then a value.
# A placeholder (`<token>`, `${VAR}`, `{token}`) is not a value.
_ASSIGNED = re.compile(
    r"(?i)\b(?:[\w-]*[_-])?(?:api[_-]?key|key|token|secret|password|passwd|pwd|credentials?"
    r"|cookie)\s*[:=]\s*[\"']?(?P<value>[^\s\"'<>{}$`]{8,})"
)
_OPAQUE = re.compile(r"(?<![\w\-+])[A-Za-z0-9_\-+]{32,}={0,2}(?![\w\-+])")
_HEX = re.compile(r"\b[0-9a-fA-F]{32,}\b")


class SecretPatternCheck(ProposalCheck):
    """Credentials by their look: the token formats of well-known services, private
    keys, JWTs, a value given to a key or password, and long opaque strings."""

    def findings(self, text: str) -> list[str]:
        found: list[str] = []
        if any(p.search(text) for p in _KNOWN):
            found.append("an access token or key")
        if any(self._looks_secret(m.group("value")) for m in _ASSIGNED.finditer(text)):
            found.append("a value given to a key, token or password")
        if _HEX.search(text) or any(self._looks_secret(m.group()) for m in _OPAQUE.finditer(text)):
            found.append("a long random-looking string")
        return found

    @staticmethod
    def _looks_secret(value: str) -> bool:
        """Mixed letters and digits, or long: a word in prose (`token: Authorization`)
        is neither."""
        letters = any(c.isalpha() for c in value)
        digits = any(c.isdigit() for c in value)
        return (letters and digits) or len(value) >= 24
