from pydantic import BaseModel

from aios.entities.runners.host_access import HostAccess

HOST_TOOLS = ("Bash",)
"""Built-in tools only an agent on a runner may get: in ai-os itself the process
environment holds every secret."""


class HostScope(BaseModel):
    """What a turn running on a runner may reach on that computer: the lower of
    what its agent asks for and what the runner allows. Paths are the runner's."""

    runner: str
    access: HostAccess
    workdir: str
    """The run's own folder, always reachable; the working directory of the run."""
    read_roots: list[str] = []
    write_roots: list[str] = []
    shell: bool = False
    """Whether Bash is offered: the agent was granted it, and where it must run
    sandboxed, the runner can."""

    def readable(self) -> list[str]:
        if self.access is HostAccess.SANDBOX:
            return [self.workdir]
        return [self.workdir, *self.read_roots, *self.write_roots]

    def writable(self) -> list[str]:
        if self.access is HostAccess.SANDBOX:
            return [self.workdir]
        return [self.workdir, *self.write_roots]
