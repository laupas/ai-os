import logging
import shutil

from aios.knowledge.knowledge_paths import KnowledgePaths
from aios.knowledge.knowledge_search import KnowledgeSearch

log = logging.getLogger(__name__)


class KnowledgeDataRemover:
    """A collection's data in `<data>/knowledge/<id>`, deleted with the collection,
    or moved when it is renamed."""

    def __init__(self, paths: KnowledgePaths, search: KnowledgeSearch) -> None:
        self._paths = paths
        self._search = search

    def remove(self, name: str) -> None:
        shutil.rmtree(self._paths.folder(name), ignore_errors=True)
        self._search.forget(name)
        log.info("knowledge: data of %s deleted", name)

    def move(self, old: str, new: str) -> None:
        source = self._paths.folder(old)
        target = self._paths.folder(new)
        self._search.forget(old)
        if source.is_dir() and not target.exists():
            source.rename(target)
