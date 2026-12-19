from dependency_injector import containers, providers

from aios.engine.agent_definitions_builder import AgentDefinitionsBuilder
from aios.engine.claude_agent_engine import ClaudeAgentEngine
from aios.engine.claude_cli_sign_in_check import ClaudeCliSignInCheck
from aios.engine.claude_connector_probe import ClaudeConnectorProbe
from aios.engine.claude_credentials import ClaudeCredentials
from aios.engine.claude_options_factory import ClaudeOptionsFactory
from aios.engine.conversation_history import ConversationHistory
from aios.engine.knowledge_prompt_section import KnowledgePromptSection
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.engine.progress_stream_mapper import ProgressStreamMapper
from aios.engine.storage_prompt_section import StoragePromptSection
from aios.engine.system_prompt_builder import SystemPromptBuilder
from aios.engine.text_stream_mapper import TextStreamMapper
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.progress.progress_labeler import ProgressLabeler


class EngineContainer(containers.DeclarativeContainer):
    agent_config = providers.Dependency()  # a getter: aios.yaml as it is now
    repo_dir = providers.Dependency()
    timezone = providers.Dependency()
    memories = providers.Dependency()
    teams = providers.Dependency(default=None)
    agents = providers.Dependency()
    connectors = providers.Dependency()
    board = providers.Dependency()
    tool_server = providers.Dependency()
    policy = providers.Dependency()
    approvals = providers.Dependency()
    clock = providers.Dependency()
    variable_resolver = providers.Dependency()
    audience = providers.Dependency()
    placement = providers.Dependency(default=None)
    permissions = providers.Dependency(default=None)
    registry = providers.Dependency(default=None)
    sign_in_links = providers.Dependency(default=None)
    relay = providers.Dependency(default=None)  # connectors for turns on a runner
    recorder = providers.Dependency(default=None)  # for a session that is gone
    languages = providers.Dependency(default=None)
    files = providers.Dependency(default=None)  # a conversation's files for connectors
    knowledge = providers.Dependency(default=None)  # who may search which collection
    storages = providers.Dependency(default=None)  # which agent reaches which storage
    steering = providers.Dependency(default=None)  # messages sent during a turn

    credentials = providers.Singleton(
        ClaudeCredentials,
        auth=providers.Callable(lambda c: lambda: c().auth, agent_config),
        resolver=variable_resolver,
    )

    labeler = providers.Singleton(ProgressLabeler)
    mapper = providers.Singleton(ProgressStreamMapper, labeler=labeler)
    gate = providers.Singleton(ToolPermissionGate, policy=policy, approvals=approvals, files=files)
    prompts = providers.Singleton(
        SystemPromptBuilder,
        agents=agents,
        clock=clock,
        timezone=timezone,
        memories=providers.Singleton(MemoryPromptSection, memories=memories, teams=teams),
        connectors=connectors,
        links=sign_in_links,
        languages=languages,
        knowledge=providers.Singleton(KnowledgePromptSection, access=knowledge),
        storages=providers.Singleton(StoragePromptSection, access=storages),
    )
    definitions = providers.Singleton(
        AgentDefinitionsBuilder,
        agents=agents,
        connectors=connectors,
        board=board,
        audience=audience,
        permissions=permissions,
        registry=registry,
        knowledge=knowledge,
        storages=storages,
    )
    options_factory = providers.Singleton(
        ClaudeOptionsFactory,
        agent_config=agent_config,
        repo_dir=repo_dir,
        prompts=prompts,
        tool_server=tool_server,
        gate=gate,
        agents=agents,
        connectors=connectors,
        definitions=definitions,
        credentials=credentials,
        audience=audience,
        relay=relay,
        steering=steering,
    )
    connector_probe = providers.Singleton(
        ClaudeConnectorProbe,
        connectors=connectors,
        board=board,
        repo_dir=repo_dir,
        credentials=credentials,
    )
    sign_in_check = providers.Singleton(
        ClaudeCliSignInCheck, credentials=credentials, repo_dir=repo_dir
    )
    engine = providers.Singleton(
        ClaudeAgentEngine,
        options_factory=options_factory,
        mapper=mapper,
        text_mapper=providers.Singleton(TextStreamMapper),
        timeout_seconds=providers.Callable(
            lambda c: lambda: c().turn_timeout_seconds, agent_config
        ),
        board=board,
        placement=placement,
        history=providers.Callable(
            lambda r: ConversationHistory(r) if r is not None else None, recorder
        ),
    )
