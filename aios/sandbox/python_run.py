from pydantic import BaseModel


class PythonRun(BaseModel):
    """What a script run in `PythonSandbox` left: its exit code, what it printed
    (cut at `PythonSandbox.MAX_OUTPUT`), why it was stopped, and its output files."""

    exit_code: int | None = None
    """None when it was stopped or crashed before it exited."""
    stdout: str = ""
    stderr: str = ""
    stopped: str | None = None
    """Why ai-os stopped it: `time` or `disk`; None when it ended by itself."""
    files: dict[str, bytes] = {}
    """The files it wrote to `/out`, by name."""
