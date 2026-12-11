from aios.entities.agents.agent import Agent
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.storage.collection import Collection


class AgentReferences(RenamePart):
    """Agents are granted skills and connectors by name, and a connector's tools
    appear in their permissions as `mcp__<connector>__<tool>`."""

    def __init__(self, agents: Collection[Agent]) -> None:
        self._agents = agents

    def _changed(self, agent: Agent, kind: RenameKind, old: str, new: str) -> Agent | None:
        if kind is RenameKind.SKILL and old in agent.skills:
            return agent.model_copy(
                update={"skills": [new if s == old else s for s in agent.skills]}
            )
        if kind is RenameKind.CONNECTOR:
            prefix = f"mcp__{old}__"
            permissions = {
                (f"mcp__{new}__{k[len(prefix) :]}" if k.startswith(prefix) else k): v
                for k, v in agent.permissions.items()
            }
            if old in agent.connectors or permissions != agent.permissions:
                connectors = {(new if k == old else k): v for k, v in agent.connectors.items()}
                return agent.model_copy(
                    update={"connectors": connectors, "permissions": permissions}
                )
        return None

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        return [
            f"agent {a.id}" for a in self._agents.all() if self._changed(a, kind, old, old + "~")
        ]

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        for agent in self._agents.all():
            changed = self._changed(agent, kind, old, new)
            if changed is not None:
                await self._agents.put(changed)
