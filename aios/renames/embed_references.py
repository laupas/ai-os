from aios.entities.embeds.embed import Embed
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class EmbedReferences(RenamePart):
    """An embedded chat names the agent its conversations go to, and the knowledge
    collections it answers from."""

    def __init__(self, embeds: Collection[Embed]) -> None:
        self._embeds = embeds

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        return [f"embedded chat {e.id}" for e in self._embeds.all() if self._names(e, kind, old)]

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for embed in self._embeds.all():
            if not self._names(embed, kind, old):
                continue
            if kind is RenameKind.AGENT:
                await self._embeds.put(embed.model_copy(update={"agent": new}))
            else:
                knowledge = [new if k == old else k for k in embed.knowledge]
                await self._embeds.put(embed.model_copy(update={"knowledge": knowledge}))

    @staticmethod
    def _names(embed: Embed, kind: RenameKind, old: str) -> bool:
        if kind is RenameKind.AGENT:
            return embed.agent == old
        return kind is RenameKind.KNOWLEDGE and old in embed.knowledge
