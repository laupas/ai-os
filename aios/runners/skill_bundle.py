import base64
from pathlib import Path


class SkillBundle:
    """The files of the skills a run may use, to write into its folder on the
    runner (`.claude/skills/<name>/`), where the CLI finds them."""

    MAX_BYTES = 20 * 1024 * 1024

    def __init__(self, skills_dir: Path) -> None:
        self._dir = Path(skills_dir)

    def files(self, names: list[str]) -> dict[str, str]:
        files: dict[str, str] = {}
        total = 0
        for name in names:
            root = (self._dir / name).resolve()
            if not root.is_dir() or root.parent != self._dir.resolve():
                continue
            for path in sorted(root.rglob("*")):
                if not path.is_file() or path.is_symlink():
                    continue
                data = path.read_bytes()
                total += len(data)
                if total > self.MAX_BYTES:
                    raise ValueError(f"the skills of this agent are over {self.MAX_BYTES} bytes")
                files[f"{name}/{path.relative_to(root).as_posix()}"] = base64.b64encode(
                    data
                ).decode()
        return files
