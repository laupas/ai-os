from enum import StrEnum


class HostAccess(StrEnum):
    """How much of the computer a runner runs on an agent may reach there. The
    agent asks for one (`Agent.host_access`), the runner allows up to one
    (`Runner.max_host_access`); the lower of the two applies."""

    SANDBOX = "sandbox"
    """Only the run's own working folder. Bash runs in the operating system's sandbox."""
    FILES = "files"
    """Also the folders the runner shares. Bash still runs in the sandbox."""
    SHELL = "shell"
    """Bash on the computer as the runner's user; the file tools still only in the
    shared folders."""
    FULL = "full"
    """Everything the runner's user may do."""

    @property
    def rank(self) -> int:
        return list(HostAccess).index(self)

    def at_most(self, other: "HostAccess") -> "HostAccess":
        return self if self.rank <= other.rank else other

    @property
    def sandboxed(self) -> bool:
        """Whether Bash runs in the operating system's sandbox."""
        return self.rank <= HostAccess.FILES.rank
