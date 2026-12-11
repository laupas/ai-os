from aios.connectors.connector_tokens import ConnectorTokens
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart


class TokenReferences(RenamePart):
    """A connector's sign-ins are kept under its name: they move with it, so nobody
    has to sign in again."""

    def __init__(self, tokens: ConnectorTokens) -> None:
        self._tokens = tokens

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is not RenameKind.CONNECTOR:
            return []
        count = sum(1 for t in self._tokens.all() if t.connector == old)
        return [f"{count} sign-in{'s' if count > 1 else ''}"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if kind is not RenameKind.CONNECTOR:
            return
        for token in [t for t in self._tokens.all() if t.connector == old]:
            moved = token.model_copy(
                update={"connector": new, "id": ConnectorTokens.key(new, token.user_id)}
            )
            await self._tokens.put(moved)
            await self._tokens.delete(old, token.user_id)
