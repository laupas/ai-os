from aios.entities.embeds.embed import Embed
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class EmbedReferences(RenamePart):
    """An embedded chat names the agent its conversations go to."""

    def __init__(self, embeds: Collection[Embed]) -> None:
        self._embeds = embeds

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is not RenameKind.AGENT:
            return []
        return [f"embedded chat {e.id}" for e in self._embeds.all() if e.agent == old]

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if kind is not RenameKind.AGENT:
            return
        for embed in self._embeds.all():
            if embed.agent == old:
                await self._embeds.put(embed.model_copy(update={"agent": new}))
