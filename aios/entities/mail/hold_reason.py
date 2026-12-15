from enum import StrEnum


class HoldReason(StrEnum):
    UNKNOWN_SENDER = "unknown_sender"
    """No user has the address as a mail account (or none with the chat right)."""
    NOT_AUTHENTICATED = "not_authenticated"
    """SPF, DKIM or DMARC did not pass as `mail.require` asks."""
    MALFORMED = "malformed"
    """Not one sender, or not a mail that could be read."""
    NO_ROUTE = "no_route"
    """A known user's mail that no route takes, with `mail.default_agent` off."""
