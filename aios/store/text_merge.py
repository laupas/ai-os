import subprocess
import tempfile
from pathlib import Path


class TextMerge:
    """Merges two changes to one text line by line, as git does: `git merge-file`
    on the common ancestor and both sides. None when they touch the same lines."""

    def merge(self, base: str, ours: str, theirs: str) -> str | None:
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for name, text in (("ours", ours), ("base", base), ("theirs", theirs)):
                path = Path(folder) / name
                path.write_text(text, "utf-8")
                paths.append(str(path))
            # Run in the scratch folder: merge-file needs no repository, and git must
            # not go looking for one around wherever ai-os happens to run.
            done = subprocess.run(
                ["git", "merge-file", "-p", *paths],
                cwd=folder,
                capture_output=True,
                timeout=30,
                check=False,
            )
        # The exit code is the number of conflicts; a negative one is an error.
        return done.stdout.decode("utf-8") if done.returncode == 0 else None
