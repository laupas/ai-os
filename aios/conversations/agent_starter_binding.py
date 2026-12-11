from aios.bootstrap.startup_step import StartupStep
from aios.tools.agent_starter import AgentStarter
from aios.tools.agent_starter_slot import AgentStarterSlot


class AgentStarterBinding(StartupStep):
    """Connects the tools' stand-in to the starter once the gateway exists."""

    def __init__(self, slot: AgentStarterSlot, starter: AgentStarter) -> None:
        self._slot = slot
        self._starter = starter

    async def run(self) -> None:
        self._slot.connect(self._starter)
