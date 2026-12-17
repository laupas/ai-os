import json
import logging
import os

from pydantic import ValidationError

from aios.entities.knowledge.knowledge_status import KnowledgeStatus
from aios.knowledge.knowledge_paths import KnowledgePaths

log = logging.getLogger(__name__)


class KnowledgeStatusFile:
    """A collection's `status.json`, written whole each time (a new file, then
    renamed), so a reader never sees half of one."""

    def __init__(self, paths: KnowledgePaths) -> None:
        self._paths = paths

    def read(self, collection: str) -> KnowledgeStatus:
        path = self._paths.status(collection)
        try:
            return KnowledgeStatus.model_validate(json.loads(path.read_text()))
        except FileNotFoundError:
            return KnowledgeStatus()
        except (ValueError, ValidationError) as exc:
            log.warning("knowledge status of %s unreadable, starting afresh: %s", collection, exc)
            return KnowledgeStatus()

    def write(self, collection: str, status: KnowledgeStatus) -> None:
        path = self._paths.status(collection)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(f".tmp-{path.name}")
        partial.write_text(status.model_dump_json(indent=2))
        os.replace(partial, path)
