from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.knowledge.knowledge_document_error import KnowledgeDocumentError
from aios.knowledge.source_listing import SourceListing
from aios.knowledge.source_reader import SourceReader


class KnowledgeSources:
    """Every document a collection's sources offer, each source by its reader. Each
    source's files have keys starting with its kind and place (`upload0/…`)."""

    def __init__(self, readers: list[SourceReader]) -> None:
        self._readers = {r.kind: r for r in readers}

    def reader(self, kind: str) -> SourceReader | None:
        return self._readers.get(kind)

    def list(self, collection: KnowledgeCollection) -> list[SourceListing]:
        """One listing per source, in the collection's order."""
        listings = []
        for index, source in enumerate(collection.sources):
            prefix = self.prefix(source.type, index)
            reader = self._readers.get(source.type)
            try:
                if reader is None:
                    raise OSError("ai-os cannot read this kind of source")
                listing = reader.list(collection.id, prefix, source)
            except OSError as exc:
                error = KnowledgeDocumentError(document=source.type, error=str(exc))
                listing = SourceListing(failed=True, errors=[error])
            listings.append(listing.model_copy(update={"prefix": prefix}))
        return listings

    @staticmethod
    def prefix(kind: str, index: int) -> str:
        """What the keys of the files of a collection's `index`-th source start with."""
        return f"{kind}{index}/"
