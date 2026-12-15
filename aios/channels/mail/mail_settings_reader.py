from aios.channels.mail.mail_settings import (
    API_KEY,
    INBOUND_DOMAIN,
    MAIL_FROM,
    WEBHOOK_SECRET,
    MailSettings,
)
from aios.variables.variable_resolver import VariableResolver


class MailSettingsReader:
    """The mail channel's values as they are now (the console's Variable, else the
    environment), read when asked."""

    def __init__(self, resolver: VariableResolver) -> None:
        self._resolver = resolver

    def read(self) -> MailSettings:
        names = (API_KEY, MAIL_FROM, WEBHOOK_SECRET, INBOUND_DOMAIN)
        return MailSettings.of({name: self._resolver.value_of(name) for name in names})
