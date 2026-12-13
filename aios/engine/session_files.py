import base64
import re
import shutil
from pathlib import Path, PurePosixPath

SESSION_ID = re.compile(r"^[A-Za-z0-9-]{1,100}$")
LONGEST = 200


class SessionFiles:
    """The Claude CLI's transcript of a session as files, to carry it from one
    computer to another: `<session>.jsonl` and the folder `<session>/` beside it
    (its subagents). They live in the CLI's folder for the working directory it
    ran in: `<config>/projects/<cwd with every other character a dash>/`.

    In ai-os this is the copy every turn resumes from; a turn on a runner takes it
    along and brings it back (`RunnerHostRun`). The runner keeps its own the same
    way (`aios_runner.session_store`).
    """

    MAX_BYTES = 20 * 1024 * 1024

    def __init__(self, config_dir: Path | None, cwd: Path) -> None:
        config = Path(config_dir) if config_dir else Path.home() / ".claude"
        self._dir = config / "projects" / self.folder_name(str(cwd))

    @staticmethod
    def folder_name(cwd: str) -> str:
        """The CLI's name for a working directory's folder. Past 200 characters it
        adds a hash of its own: such a folder is not worked out here."""
        name = re.sub(r"[^A-Za-z0-9]", "-", cwd)
        if len(name) > LONGEST:
            raise ValueError("a working directory too long to name its session folder")
        return name

    @staticmethod
    def check(session_id: str) -> str:
        if not SESSION_ID.match(session_id):
            raise ValueError(f"not a session id: {session_id!r}")
        return session_id

    def read(self, session_id: str) -> dict[str, str] | None:
        """The session's files (path in the folder: base64), or None when there is
        no transcript here or it is too big to carry."""
        transcript = self._dir / f"{self.check(session_id)}.jsonl"
        if not transcript.is_file():
            return None
        paths = [transcript]
        folder = self._dir / session_id
        if folder.is_dir():
            paths += sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink())
        files, total = {}, 0
        for path in paths:
            data = path.read_bytes()
            total += len(data)
            if total > self.MAX_BYTES:
                return None
            files[path.relative_to(self._dir).as_posix()] = base64.b64encode(data).decode()
        return files

    def write(self, session_id: str, files: dict[str, str]) -> None:
        """Puts the session's files in place of whatever was here of it."""
        self.check(session_id)
        if f"{session_id}.jsonl" not in files:
            raise ValueError("a session without its transcript")
        for relative in files:
            self._check_path(session_id, relative)
        self.drop(session_id)
        for relative, content in files.items():
            target = self._dir / relative
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            target.write_bytes(base64.b64decode(content))
            target.chmod(0o600)

    def drop(self, session_id: str) -> None:
        """Forgets the session here: a copy known to be behind must not be resumed."""
        self.check(session_id)
        (self._dir / f"{session_id}.jsonl").unlink(missing_ok=True)
        folder = self._dir / session_id
        if folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder, ignore_errors=True)

    @staticmethod
    def _check_path(session_id: str, relative: str) -> None:
        path = PurePosixPath(relative)
        inside = relative == f"{session_id}.jsonl" or (
            len(path.parts) > 1 and path.parts[0] == session_id
        )
        if path.is_absolute() or ".." in path.parts or not inside:
            raise ValueError(f"not a file of session {session_id}: {relative!r}")
