import logging
import secrets

from aios.bootstrap.startup_step import StartupStep
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.default_groups import DefaultGroups
from aios.web.login.web_passwords import WebPasswords

log = logging.getLogger(__name__)


class OwnerPasswordSeed(StartupStep):
    """Gives a fresh installation's owner a first console password from
    `AIOS_OWNER_PASSWORD`, so a one-shot deployment can start with
    the password login and nobody else can sign in first. Without the variable,
    when the console offers the password login (`generate`), ai-os makes one and
    logs it once, so a new installation can be signed in to at all.

    Only while the owner is the only user and nobody has a password: once the
    console has passwords, they are its own and the variable changes nothing.
    """

    def __init__(
        self,
        users: Collection[User],
        passwords: WebPasswords,
        password: str | None,
        generate: bool = False,
    ) -> None:
        self._users = users
        self._passwords = passwords
        self._password = password
        self._generate = generate

    async def run(self) -> None:
        if not (self._password or self._generate) or self._passwords.user_ids():
            return
        users = self._users.all()
        if len(users) != 1 or DefaultGroups.OWNER not in users[0].group_ids:
            return
        owner = users[0]
        if not self._password:
            made = secrets.token_urlsafe(12)
            await self._passwords.set(owner.id, made, "ai-os")
            log.warning(
                "the console's first password, shown only now: sign in as %s with %s, "
                "then change it under Settings → People",
                owner.name,
                made,
            )
            return
        try:
            await self._passwords.set(owner.id, self._password, "AIOS_OWNER_PASSWORD")
        except ValueError as error:
            log.error("AIOS_OWNER_PASSWORD not used: %s", error)
            return
        log.info("set the console password of %s from AIOS_OWNER_PASSWORD", owner.name)
