from pydantic import BaseModel, ConfigDict

from aios.config.mail_authentication_requirement import MailAuthenticationRequirement
from aios.config.unknown_senders import UnknownSenders


class MailConfig(BaseModel):
    """Mail ai-os receives (the `mail` channel with inbound on)."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    unknown_senders: UnknownSenders = UnknownSenders.HOLD
    """A mail from an address no user has, or that does not pass `require`: `hold`
    (an administrator decides) or `refuse` (dropped). Never answered."""
    require: MailAuthenticationRequirement = MailAuthenticationRequirement.DMARC
    """The check that must pass: `dmarc`, `dkim`, `spf` or `none`."""
    default_agent: bool = True
    """A known user's mail no route takes goes to the orchestrator; off, it is held
    (or refused)."""
    max_attachments: int = 10
    held_days: int = 14
    """Held mail is deleted after this many days."""
