from datetime import timedelta

from aios.common.clock import Clock
from aios.entities.runners.runner import Runner
from aios.entities.tokens.token_kind import TokenKind
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.tokens.api_tokens import ApiTokens


class RunnerJoin:
    """How a computer becomes a runner, and proves it is one afterwards.

    An administrator gets a join token (`TokenKind.RUNNER_JOIN`), shown once and
    good for `VALID` and a single use. The computer trades it, with its public key,
    for the runner's own token (`TokenKind.RUNNER`), which it then sends with every
    connection. Both are `ApiTokens`, bound to the runner by `subject`. A new join
    token replaces the runner's token once it is used, so a lost computer is shut
    out by joining another one (or removing the runner).
    """

    VALID = timedelta(hours=1)

    def __init__(
        self,
        runners: Collection[Runner],
        tokens: ApiTokens,
        registry: RunnerRegistry,
        clock: Clock,
    ) -> None:
        self._runners = runners
        self._tokens = tokens
        self._registry = registry
        self._clock = clock

    async def invite(self, runner: Runner, created_by: str | None = None) -> str:
        await self._tokens.revoke_subject(TokenKind.RUNNER_JOIN, runner.id)
        _, token = await self._tokens.issue(
            TokenKind.RUNNER_JOIN,
            subject=runner.id,
            name=f"join {runner.id}",
            lifetime=self.VALID,
            created_by=created_by,
        )
        return token

    def join_pending(self, runner: Runner) -> bool:
        return bool(self._tokens.of_subject(TokenKind.RUNNER_JOIN, runner.id))

    def joined(self, runner: Runner) -> bool:
        return bool(self._tokens.of_subject(TokenKind.RUNNER, runner.id))

    async def redeem(self, token: str, public_key: str) -> tuple[Runner, str] | None:
        """The runner and its new token, or None for a token that is wrong, used
        or expired."""
        if not CredentialSealer.valid_key(public_key):
            return None
        invitation = self._tokens.read(token, TokenKind.RUNNER_JOIN)
        if invitation is None or invitation.subject is None:
            return None
        await self._tokens.revoke(invitation.id)
        runner = self._runners.get(invitation.subject)
        if runner is None:
            return None
        await self._tokens.revoke_subject(TokenKind.RUNNER, runner.id)
        _, secret = await self._tokens.issue(
            TokenKind.RUNNER, subject=runner.id, name=f"runner {runner.id}"
        )
        joined = runner.model_copy(
            update={"public_key": public_key, "joined_at": self._clock.now()}
        )
        await self._runners.put(joined)
        self._registry.kick(runner.id)
        return joined, secret

    async def authenticate(self, secret: str) -> Runner | None:
        token = self._tokens.read(secret, TokenKind.RUNNER)
        if token is None or token.subject is None:
            return None
        runner = self._runners.get(token.subject)
        if runner is None or not runner.enabled:
            return None
        await self._tokens.touch(token)
        return runner

    async def forget(self, runner_id: str) -> None:
        """Ends a removed runner's tokens, so a new runner of the same name starts
        without them."""
        await self._tokens.revoke_subject(TokenKind.RUNNER_JOIN, runner_id)
        await self._tokens.revoke_subject(TokenKind.RUNNER, runner_id)
