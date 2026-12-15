from pydantic import BaseModel

API_KEY = "RESEND_API_KEY"
MAIL_FROM = "AIOS_MAIL_FROM"
WEBHOOK_SECRET = "RESEND_WEBHOOK_SECRET"
INBOUND_DOMAIN = "AIOS_MAIL_INBOUND_DOMAIN"


class MailSettings(BaseModel):
    """The mail channel's values (Variables in the console, or the environment)."""

    api_key: str | None = None
    mail_from: str | None = None
    webhook_secret: str | None = None
    inbound_domain: str | None = None

    @classmethod
    def of(cls, values: dict[str, str | None]) -> "MailSettings":
        domain = (values.get(INBOUND_DOMAIN) or "").strip().lower().lstrip("@") or None
        return cls(
            api_key=values.get(API_KEY),
            mail_from=values.get(MAIL_FROM),
            webhook_secret=values.get(WEBHOOK_SECRET),
            inbound_domain=domain,
        )

    @property
    def inbound(self) -> bool:
        """Whether mail is received: a webhook secret and a domain to receive at."""
        return bool(self.webhook_secret and self.inbound_domain)

    def address(self, local_part: str) -> str | None:
        return f"{local_part}@{self.inbound_domain}" if self.inbound_domain else None
