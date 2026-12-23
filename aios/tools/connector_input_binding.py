from aios.bootstrap.startup_step import StartupStep
from aios.tools.connector_input_slot import ConnectorInputSlot
from aios.tools.connector_input_source import ConnectorInputSource


class ConnectorInputBinding(StartupStep):
    """Connects the tools' stand-in to the fetcher once the catalog and the policy
    exist."""

    def __init__(self, slot: ConnectorInputSlot, fetcher: ConnectorInputSource) -> None:
        self._slot = slot
        self._fetcher = fetcher

    async def run(self) -> None:
        self._slot.connect(self._fetcher)
