import json
import logging
from pathlib import Path

from pydantic import ValidationError

from aios.entities.store.store_update_state import StoreUpdateState

log = logging.getLogger(__name__)


class StoreUpdateStateFile:
    """The Store check's state, one JSON file in the data dir: it is the
    installation's runtime state, not configuration, so not in the repository."""

    def __init__(self, path: Path) -> None:
        self._path = Path(path)

    def read(self) -> StoreUpdateState:
        try:
            return StoreUpdateState.model_validate(json.loads(self._path.read_text()))
        except FileNotFoundError:
            return StoreUpdateState()
        except (ValueError, ValidationError):
            log.warning("store updates: %s is unreadable, starting afresh", self._path)
            return StoreUpdateState()

    def write(self, state: StoreUpdateState) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fresh = self._path.with_name(self._path.name + ".new")
        fresh.write_text(state.model_dump_json(indent=2))
        fresh.replace(self._path)
