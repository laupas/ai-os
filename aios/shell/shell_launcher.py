import os
import shutil
from pathlib import Path

from aios.shell.pty_shell import PtyShell

PASSED_ON = (
    "PATH",
    "HOME",
    "USER",
    "LANG",
    "LC_ALL",
    "TZ",
    "AIOS_DATA_DIR",
    "AIOS_CONFIG_DIR",
    "AIOS_STORAGES_DIR",
    "AIOS_REPO_DIR",
    "CLAUDE_CONFIG_DIR",
    "UV_PROJECT_ENVIRONMENT",
    "VIRTUAL_ENV",
)
"""What the shell gets of ai-os's environment: where things are, nothing secret.
This keeps secrets off the screen (`env`), it does not hide them: the shell is the
same user as ai-os and may read `/proc/<ai-os>/environ` and the data directory."""


class ShellLauncher:
    """Starts the console's shell (`ShellRoutes`): bash, or sh where there is none,
    in the data directory, as the user ai-os runs as."""

    def __init__(self, cwd: Path) -> None:
        self._cwd = Path(cwd)

    async def start(self, cols: int, rows: int) -> PtyShell:
        bash = shutil.which("bash")
        command = [bash, "-i"] if bash else ["/bin/sh", "-i"]
        env = {name: os.environ[name] for name in PASSED_ON if name in os.environ}
        env.setdefault("PATH", os.defpath)
        env.setdefault("LANG", "C.UTF-8")
        env["TERM"] = "xterm-256color"
        env["SHELL"] = command[0]
        env["PS1"] = r"\u@ai-os:\w\$ "
        cwd = self._cwd if self._cwd.is_dir() else Path.home()
        return await PtyShell.start(command, env, str(cwd), cols, rows)
