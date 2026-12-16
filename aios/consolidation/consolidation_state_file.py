import json
import logging
from pathlib import Path

from pydantic import ValidationError

from aios.entities.memories.consolidation_state import ConsolidationState

log = logging.getLogger(__name__)


class ConsolidationStateFile:
    """Memory consolidation's schedule state, one JSON file in the data dir: runtime
    state of the installation, not configuration, so not in the repository."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def read(self) -> ConsolidationState:
        try:
            return ConsolidationState.model_validate(json.loads(self._path.read_text()))
        except FileNotFoundError:
            return ConsolidationState()
        except (ValueError, ValidationError):
            log.warning("memory consolidation: %s is unreadable, starting afresh", self._path)
            return ConsolidationState()

    def write(self, state: ConsolidationState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fresh = self._path.with_name(self._path.name + ".new")
        fresh.write_text(state.model_dump_json(indent=2))
        fresh.replace(self._path)
