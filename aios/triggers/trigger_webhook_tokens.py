from aios.entities.tokens.api_token import ApiToken
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.triggers.trigger import Trigger
from aios.tokens.api_tokens import ApiTokens


class TriggerWebhookTokens:
    """The token a caller sends to start a trigger through its webhook: an
    `ApiToken` of `TokenKind.TRIGGER`, shown once when it is made.

    It is good only for the trigger it was made for, under its name or one it had
    before (`Trigger.aliases`), only while the trigger runs as the user it was made
    for, and only for a trigger no newer than the token: a trigger deleted and made
    again under the same name does not inherit it."""

    def __init__(self, tokens: ApiTokens) -> None:
        self._tokens = tokens

    async def issue(self, trigger: Trigger, created_by: str | None = None) -> str:
        """A new token for `trigger`; any it had before stops working."""
        await self.forget(trigger)
        _, token = await self._tokens.issue(
            TokenKind.TRIGGER,
            user_id=trigger.user_id,
            subject=trigger.id,
            name=f"trigger {trigger.id}",
            created_by=created_by,
        )
        return token

    def matching(self, token: str | None, trigger: Trigger) -> ApiToken | None:
        found = self._tokens.read(token, TokenKind.TRIGGER)
        if found is None:
            return None
        if found.subject != trigger.id and found.subject not in trigger.aliases:
            return None
        if found.user_id != trigger.user_id:
            return None
        if trigger.created_at is not None and found.created_at < trigger.created_at:
            return None
        return found

    async def forget(self, trigger: Trigger) -> None:
        for name in (trigger.id, *trigger.aliases):
            await self._tokens.revoke_subject(TokenKind.TRIGGER, name)
