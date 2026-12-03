import base64
import os
import re
import shutil
from pathlib import Path

KEY = re.compile(r"^[A-Za-z0-9_.-]{1,120}$")


class Workspace:
    """The runs' folders: `/tmp/aios-runner-<uid>/<key>`, outside the home folder
    (which an agent in the sandbox may not read). The key is per conversation and
    agent, so the CLI finds its session again; ai-os works out the same path from
    `root`, which the runner reports when it connects."""

    def __init__(self) -> None:
        base = Path(f"/tmp/aios-runner-{os.getuid()}")
        base.mkdir(mode=0o700, exist_ok=True)
        self.root = os.path.realpath(base)

    def folder(self, key: str) -> Path:
        if not KEY.match(key) or key in {".", ".."}:
            raise ValueError(f"not a run key: {key!r}")
        folder = Path(self.root) / key
        folder.mkdir(mode=0o700, exist_ok=True)
        return folder

    @staticmethod
    def write_skills(folder: Path, files: dict[str, str]) -> None:
        skills = folder / ".claude" / "skills"
        if skills.exists():
            shutil.rmtree(skills)
        for relative, content in files.items():
            target = (skills / relative).resolve()
            if not str(target).startswith(str(skills.resolve()) + os.sep):
                raise ValueError(f"a skill file outside the skills: {relative}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(content))

    @staticmethod
    def clear(folder: Path) -> None:
        """Empties a sandboxed run's folder; the folder itself stays, so the path,
        and with it the session, is the same next time."""
        for entry in folder.iterdir():
            if entry.is_dir() and not entry.is_symlink():
                shutil.rmtree(entry, ignore_errors=True)
            else:
                entry.unlink(missing_ok=True)
