import platform
import shutil


class SandboxCheck:
    """Whether the Claude CLI can sandbox Bash here: `sandbox-exec` on macOS,
    bubblewrap and socat on Linux. Without it, agents below `shell` get no Bash."""

    @staticmethod
    def available() -> bool:
        system = platform.system()
        if system == "Darwin":
            return shutil.which("sandbox-exec") is not None
        if system == "Linux":
            return shutil.which("bwrap") is not None and shutil.which("socat") is not None
        return False
