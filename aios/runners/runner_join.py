from datetime import timedelta

from aios.common.clock import Clock
from aios.entities.runners.runner import Runner
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.triggers.webhook_token import WebhookToken


class RunnerJoin:
    """How a computer becomes a runner, and proves it is one afterwards.

    An administrator gets a join token, shown once and good for `VALID` and a
    single use. The computer trades it, with its public key, for the runner's own
    secret, which it then sends with every connection. Only hashes are stored.
    A new join token replaces the runner's secret once it is used, so a lost
    computer is shut out by joining another one (or removing the runner).
    """

    VALID = timedelta(hours=1)

    def __init__(self, runners: Collection[Runner], registry: RunnerRegistry, clock: Clock) -> None:
        self._runners = runners
        self._registry = registry
        self._clock = clock

    async def invite(self, runner: Runner) -> str:
        token = WebhookToken.new()
        await self._runners.put(
            runner.model_copy(
                update={
                    "join_sha256": WebhookToken.hash(token),
                    "join_expires_at": self._clock.now() + self.VALID,
                }
            )
        )
        return token

    async def redeem(self, token: str, public_key: str) -> tuple[Runner, str] | None:
        """The runner and its new secret, or None for a token that is wrong,
        used or expired."""
        if not CredentialSealer.valid_key(public_key):
            return None
        now = self._clock.now()
        runner = self._runners.find(
            lambda r: (
                WebhookToken.matches(token, r.join_sha256)
                and r.join_expires_at is not None
                and r.join_expires_at > now
            )
        )
        if runner is None:
            return None
        secret = WebhookToken.new()
        joined = runner.model_copy(
            update={
                "token_sha256": WebhookToken.hash(secret),
                "public_key": public_key,
                "join_sha256": None,
                "join_expires_at": None,
                "joined_at": now,
            }
        )
        await self._runners.put(joined)
        self._registry.kick(runner.id)
        return joined, secret

    def authenticate(self, secret: str) -> Runner | None:
        return self._runners.find(
            lambda r: r.enabled and WebhookToken.matches(secret, r.token_sha256)
        )
