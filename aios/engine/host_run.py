from abc import ABC, abstractmethod

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport import Transport

from aios.approvals.host_paths import HostPaths
from aios.approvals.host_scope import HostScope


class HostRun(ABC):
    """A turn placed on a runner: what it may reach there, and the transport that
    carries the Claude CLI's stream between that computer and this one."""

    @property
    @abstractmethod
    def scope(self) -> HostScope: ...

    @property
    @abstractmethod
    def paths(self) -> HostPaths: ...

    @abstractmethod
    def adapt(self, options: ClaudeAgentOptions) -> ClaudeAgentOptions:
        """The options as they apply on the runner: only what may leave ai-os, and
        the sandbox the scope asks for."""

    @abstractmethod
    def transport(self, options: ClaudeAgentOptions) -> Transport: ...

    async def keep_session(self, session_id: str | None) -> None:
        """After the turn: brings the session's transcript back to ai-os, so the
        next turn may resume it anywhere. Nothing to do where it ran here."""
        return
