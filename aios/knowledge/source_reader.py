from abc import ABC, abstractmethod

from pydantic import BaseModel

from aios.knowledge.source_listing import SourceListing


class SourceReader(ABC):
    """Lists the documents one kind of source offers. Blocking: run it in a thread.
    A new kind of source is an entity in `KnowledgeSource`, a class here and an
    entry in `KnowledgeSources`."""

    @property
    @abstractmethod
    def kind(self) -> str:
        """The source's `type`."""

    @abstractmethod
    def list(self, collection: str, prefix: str, source: BaseModel) -> SourceListing:
        """`prefix` starts each file's key: it names the source in the collection."""
