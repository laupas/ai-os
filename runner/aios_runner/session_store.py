import base64
import re
import shutil
from pathlib import Path, PurePosixPath

SESSION_ID = re.compile(r"^[A-Za-z0-9-]{1,100}$")
LONGEST = 200
MAX_BYTES = 20 * 1024 * 1024


class SessionStore:
    """The Claude CLI's transcripts of the sessions run in one folder: where the
    CLI keeps them (`<config>/projects/<folder with every other character a
    dash>/`), so ai-os can bring a session along and take it back. The same
    layout as `aios.engine.session_files` on the other side."""

    def __init__(self, config_dir: Path, folder: Path) -> None:
        name = re.sub(r"[^A-Za-z0-9]", "-", str(folder))
        if len(name) > LONGEST:
            raise ValueError("a folder too long to name its session folder")
        self._dir = Path(config_dir) / "projects" / name

    def put(self, session_id: str, files: dict[str, str] | None) -> None:
        """Puts the session in place of whatever was here of it; None drops it."""
        self._check(session_id)
        if files is not None:
            if f"{session_id}.jsonl" not in files:
                raise ValueError("a session without its transcript")
            for relative in files:
                self._check_path(session_id, relative)
        self._drop(session_id)
        for relative, content in (files or {}).items():
            target = self._dir / relative
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(content))
            target.chmod(0o600)

    def get(self, session_id: str) -> dict[str, str]:
        self._check(session_id)
        transcript = self._dir / f"{session_id}.jsonl"
        if not transcript.is_file():
            raise FileNotFoundError(f"no transcript of session {session_id}")
        paths = [transcript]
        folder = self._dir / session_id
        if folder.is_dir():
            paths += sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink())
        files, total = {}, 0
        for path in paths:
            data = path.read_bytes()
            total += len(data)
            if total > MAX_BYTES:
                raise ValueError(f"the session is over {MAX_BYTES} bytes")
            files[path.relative_to(self._dir).as_posix()] = base64.b64encode(data).decode()
        return files

    def _drop(self, session_id: str) -> None:
        (self._dir / f"{session_id}.jsonl").unlink(missing_ok=True)
        folder = self._dir / session_id
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)

    @staticmethod
    def _check(session_id: str) -> None:
        if not SESSION_ID.match(session_id):
            raise ValueError(f"not a session id: {session_id!r}")

    @staticmethod
    def _check_path(session_id: str, relative: str) -> None:
        path = PurePosixPath(relative)
        inside = relative == f"{session_id}.jsonl" or (
            len(path.parts) > 1 and path.parts[0] == session_id
        )
        if path.is_absolute() or ".." in path.parts or not inside:
            raise ValueError(f"not a file of session {session_id}: {relative!r}")
