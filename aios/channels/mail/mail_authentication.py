from pydantic import BaseModel

from aios.channels.mail.mail_auth_result import MailAuthResult
from aios.config.mail_authentication_requirement import MailAuthenticationRequirement


class MailAuthentication(BaseModel):
    """SPF, DKIM and DMARC as the server that received the mail judged them. Only
    a transport ai-os trusts fills this in (Resend's receiving server); a header in
    the mail itself is never believed, since the sender wrote it."""

    spf: MailAuthResult = MailAuthResult.UNKNOWN
    dkim: MailAuthResult = MailAuthResult.UNKNOWN
    dmarc: MailAuthResult = MailAuthResult.UNKNOWN

    def satisfies(self, requirement: MailAuthenticationRequirement) -> bool:
        if requirement is MailAuthenticationRequirement.NONE:
            return True
        return getattr(self, requirement.value) is MailAuthResult.PASS

    @property
    def strong(self) -> bool:
        """DKIM and DMARC both passed: what answering an approval by mail needs."""
        return self.dkim is MailAuthResult.PASS and self.dmarc is MailAuthResult.PASS

    def summary(self) -> str:
        return f"spf={self.spf} dkim={self.dkim} dmarc={self.dmarc}"
