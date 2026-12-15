from enum import StrEnum


class MailAuthenticationRequirement(StrEnum):
    """Which result of the receiving server must pass for a mail to count as
    coming from its sender. DMARC is the one that ties the From address to the
    domain that sent it."""

    DMARC = "dmarc"
    DKIM = "dkim"
    SPF = "spf"
    NONE = "none"
