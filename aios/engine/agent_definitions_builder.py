from claude_agent_sdk import AgentDefinition

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_grant_rule import (
    DATA_TOOLS,
    DELEGATE_TOOLS,
    FILE_TOOLS,
    KNOWLEDGE_TOOLS,
    SWITCHED_TOOLS,
    TURN_TOOLS,
)
from aios.agents.skill_proposal_switch import SkillProposalSwitch
from aios.approvals.permission_settings import PermissionSettings
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.knowledge.knowledge_guidance import KnowledgeGuidance
from aios.storage.collection_registry import CollectionRegistry
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_guidance import StorageGuidance
from aios.users.audience import Audience


class AgentDefinitionsBuilder:
    """The subagents of a turn, as SDK definitions, from the agent catalog.

    Their `tools` decide what each subagent *sees*; `AgentGrantRule` decides what it
    may *do*. A connector granted whole whose tools are not known yet (it has not
    been started since ai-os did) leaves `tools` unset, so the subagent sees every
    tool and the rule refuses the ones it was not granted.

    Only the agents available to the turn's user are offered, and only with the
    connectors available to them. Agents on runners are not subagents: they are
    reached with `run_remote_agent`. Each one sees the data tools when its
    `permissions` let it read any collection, `propose_skill` when its
    `propose_skills` setting is on, the knowledge search, with how to cite, when a
    knowledge collection available to the user names it, and the file tools, with
    the storages it reaches, when a storage the user may read grants it.
    """

    def __init__(
        self,
        agents: AgentCatalog,
        connectors: ConnectorCatalog,
        board: ConnectorStatusBoard,
        audience: Audience,
        permissions: PermissionSettings | None = None,
        registry: CollectionRegistry | None = None,
        proposals: SkillProposalSwitch | None = None,
        knowledge: KnowledgeAccess | None = None,
        storages: StorageAccess | None = None,
    ) -> None:
        self._proposals = proposals or SkillProposalSwitch()
        self._storages = storages
        self._knowledge = knowledge
        self._agents = agents
        self._connectors = connectors
        self._board = board
        self._audience = audience
        self._permissions = permissions
        self._registry = registry

    def delegates_for(self, user: User) -> list[Agent]:
        return [a for a in self._agents.delegates_for(user) if not a.remote]

    def build(self, user: User, conversation_id: str | None = None) -> dict[str, AgentDefinition]:
        return {
            spec.name: AgentDefinition(
                description=spec.description,
                prompt=self._prompt(spec, user, conversation_id),
                tools=self._tools(spec, user, conversation_id),
                skills=spec.skills or None,
                model=spec.model,
            )
            for spec in self.delegates_for(user)
        }

    def skills(self, main: Agent, delegating: bool, user: User) -> list[str]:
        """Every skill the turn's agents may use: the session loads only these."""
        specs = [main, *(self.delegates_for(user) if delegating else [])]
        return sorted({skill for spec in specs for skill in spec.skills})

    @staticmethod
    def delegates_work(spec: Agent) -> bool:
        return any(t in spec.builtin_tools for t in DELEGATE_TOOLS)

    def _prompt(self, spec: Agent, user: User, conversation_id: str | None) -> str:
        prompt = self._agents.prompt_of(spec, user)
        collections = self._collections(spec, user, conversation_id)
        lines = [prompt]
        if collections:
            lines += KnowledgeGuidance.lines(collections)
        lines += StorageGuidance.lines(self._reached(spec, user, conversation_id))
        return prompt if len(lines) == 1 else "\n".join(lines)

    def _reached(self, spec: Agent, user: User, conversation_id: str | None) -> list:
        if self._storages is None:
            return []
        return self._storages.for_agent(spec.id, user, conversation_id)

    def _collections(self, spec: Agent, user: User, conversation_id: str | None) -> list:
        if self._knowledge is None:
            return []
        return self._knowledge.for_agent(spec.id, user, conversation_id)

    def _tools(
        self, spec: Agent, user: User, conversation_id: str | None = None
    ) -> list[str] | None:
        tools = [t for t in spec.builtin_tools if t not in DELEGATE_TOOLS]
        if spec.skills:
            tools.append("Skill")
        for server, granted in spec.connectors.items():
            if not self._connectors.is_enabled(server):
                continue
            if server != ConnectorCatalog.BUILTIN and not self._connectors.available_to(
                server, user, self._audience
            ):
                continue
            names = granted if granted is not None else self._known_tools(server)
            if names is None:
                return None
            tools += [f"mcp__{server}__{name}" for name in names]
        if self._reaches_data(spec):
            prefix = f"mcp__{ConnectorCatalog.BUILTIN}__"
            tools += [prefix + name for name in DATA_TOOLS if prefix + name not in tools]
        prefix = f"mcp__{ConnectorCatalog.BUILTIN}__"
        if self._collections(spec, user, conversation_id):
            tools += [prefix + name for name in KNOWLEDGE_TOOLS if prefix + name not in tools]
        if self._reached(spec, user, conversation_id):
            tools += [prefix + name for name in FILE_TOOLS if prefix + name not in tools]
        tools += [prefix + name for name in TURN_TOOLS if prefix + name not in tools]
        if self._proposals.on(spec):
            tools += [prefix + name for name in SWITCHED_TOOLS if prefix + name not in tools]
        return tools

    def proposes_skills(self, spec: Agent) -> bool:
        """Whether `spec` sees `propose_skill`: a main thread sees every ai-os tool
        unless left out."""
        return self._proposals.on(spec)

    def _reaches_data(self, spec: Agent) -> bool:
        if self._permissions is None or self._registry is None:
            return False
        definitions = [c.definition for c in self._registry.all()]
        return self._permissions.reaches_data(spec.id, definitions)

    def _known_tools(self, server: str) -> list[str] | None:
        if server == ConnectorCatalog.BUILTIN:
            return self._connectors.builtin_tools()
        return self._board.tools_of(server)
