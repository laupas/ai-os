from aios.channels.mail.parsed_mail import ParsedMail


class MailLoopGuard:
    """Mail ai-os must not answer, so two automatic senders never answer each other
    for ever: auto-replies, lists and bulk mail, bounces, and mail from ai-os's own
    addresses. (What ai-os sends says `Auto-Submitted: auto-replied` for the same
    reason at the other end.)"""

    def __init__(self, own_addresses: list[str], own_domain: str | None) -> None:
        self._own = {a.lower() for a in own_addresses if a}
        self._domain = (own_domain or "").lower()

    def ignores(self, mail: ParsedMail) -> bool:
        if mail.automatic:
            return True
        for sender in mail.senders:
            if sender in self._own or (self._domain and sender.endswith("@" + self._domain)):
                return True
        return False
