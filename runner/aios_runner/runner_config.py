import json
import os
from pathlib import Path

from pydantic import BaseModel

HOME = Path.home() / ".aios-runner"


class RunnerConfig(BaseModel):
    """What the runner keeps after joining: where ai-os is, its name and secret,
    and its private key. Readable by its user only."""

    url: str
    runner: str
    secret: str
    private_key: str

    @staticmethod
    def path() -> Path:
        return HOME / "config.json"

    @classmethod
    def load(cls) -> "RunnerConfig":
        return cls.model_validate_json(cls.path().read_text())

    def save(self) -> None:
        HOME.mkdir(mode=0o700, exist_ok=True)
        path = self.path()
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as file:
            json.dump(self.model_dump(), file, indent=2)
