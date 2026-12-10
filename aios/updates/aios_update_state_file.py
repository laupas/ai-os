import json
import logging
from pathlib import Path

from pydantic import ValidationError

from aios.entities.updates.aios_update_state import AiosUpdateState

log = logging.getLogger(__name__)


class AiosUpdateStateFile:
    """The ai-os update check's state, one JSON file in the data dir: runtime state of
    the installation, not configuration, so not in the repository."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def read(self) -> AiosUpdateState:
        try:
            return AiosUpdateState.model_validate(json.loads(self._path.read_text()))
        except FileNotFoundError:
            return AiosUpdateState()
        except (ValueError, ValidationError):
            log.warning("ai-os updates: %s is unreadable, starting afresh", self._path)
            return AiosUpdateState()

    def write(self, state: AiosUpdateState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fresh = self._path.with_name(self._path.name + ".new")
        fresh.write_text(state.model_dump_json(indent=2))
        fresh.replace(self._path)
