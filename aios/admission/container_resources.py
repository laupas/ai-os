import os
from pathlib import Path

from pydantic import BaseModel


class ContainerResources(BaseModel):
    """Memory of the container (cgroup v2) and how many Claude CLIs run in it right
    now. Each value is None where it cannot be read, e.g. outside a container."""

    memory_bytes: int | None = None
    memory_limit_bytes: int | None = None
    cli_processes: int | None = None
    cpus: int | None = None

    @classmethod
    def read(
        cls, cgroup: Path = Path("/sys/fs/cgroup"), proc: Path = Path("/proc")
    ) -> "ContainerResources":

        return cls(
            memory_bytes=cls._number(cgroup / "memory.current"),
            memory_limit_bytes=cls._number(cgroup / "memory.max"),
            cli_processes=cls._clis(proc),
            cpus=os.cpu_count(),
        )

    @staticmethod
    def _number(path: Path) -> int | None:
        try:
            text = path.read_text().strip()
        except OSError:
            return None
        return int(text) if text.isdigit() else None  # "max" means no limit

    @staticmethod
    def _clis(proc: Path) -> int | None:
        """Processes started as the Claude CLI: node running `claude`, or its binary."""
        if not proc.is_dir():
            return None
        count = 0
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                args = (entry / "cmdline").read_bytes().split(b"\0")
            except OSError:
                continue
            if any(Path(a.decode(errors="replace")).name in {"claude", "cli.js"} for a in args[:2]):
                count += 1
        return count
