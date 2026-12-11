import asyncio
import re
import shutil
from datetime import datetime
from pathlib import Path

from aios.cleanup.cleanup_part import CleanupPart

SUFFIX = ".jsonl"
SESSION = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(\.jsonl)?$")
"""A session's transcript or its folder; anything else in a project is left alone."""


class TranscriptCleanup(CleanupPart):
    """Deletes the agents' session transcripts unchanged since `before`: the Claude
    CLI's files in `<CLAUDE_CONFIG_DIR>/projects/<project>/`, a `<session>.jsonl` and
    the `<session>/` folder beside it. A conversation whose transcript is gone starts a
    new session (`ClaudeAgentEngine`).

    Only with `CLAUDE_CONFIG_DIR` set: without it the CLI writes to the home folder of
    whoever runs ai-os, where the transcripts are not only ai-os's.
    """

    key = "transcripts"

    def __init__(self, claude_dir: Path | None) -> None:
        self._claude_dir = Path(claude_dir) if claude_dir else None

    async def clean(self, before: datetime) -> int:
        if self._claude_dir is None:
            raise RuntimeError("CLAUDE_CONFIG_DIR is not set, so transcripts are left alone")
        return await asyncio.to_thread(self._clean, self._claude_dir / "projects", before)

    @classmethod
    def _clean(cls, root: Path, before: datetime) -> int:
        if not root.is_dir():
            return 0
        limit = before.timestamp()
        count = 0
        for project in (p for p in root.iterdir() if p.is_dir() and not p.is_symlink()):
            for entry in list(project.iterdir()):
                if (
                    not SESSION.match(entry.name)
                    or entry.is_symlink()
                    or cls._newest(entry) >= limit
                ):
                    continue
                if entry.is_dir():
                    shutil.rmtree(entry)
                else:
                    entry.unlink()
                    count += entry.suffix == SUFFIX
        return count

    @staticmethod
    def _newest(entry: Path) -> float:
        """The last change to a file, or to anything in a folder."""
        newest = entry.lstat().st_mtime
        if entry.is_dir():
            for child in entry.rglob("*"):
                newest = max(newest, child.lstat().st_mtime)
        return newest
