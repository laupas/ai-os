from aios.bootstrap.startup_step import StartupStep
from aios.tools.remote_agents import RemoteAgents
from aios.tools.remote_agents_slot import RemoteAgentsSlot


class RemoteAgentsBinding(StartupStep):
    """Connects the tools' stand-in to the runners' delegation once both exist."""

    def __init__(self, slot: RemoteAgentsSlot, delegation: RemoteAgents) -> None:
        self._slot = slot
        self._delegation = delegation

    async def run(self) -> None:
        self._slot.connect(self._delegation)
