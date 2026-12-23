from dependency_injector import containers, providers

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.liftable_rule import LiftableRule
from aios.config.ai_notice_config import AiNoticeConfig
from aios.config.python_config import PythonConfig
from aios.sandbox.python_sandbox import PythonSandbox
from aios.sandbox.wasi_python import WasiPython
from aios.skill_proposals.open_skill_proposals import OpenSkillProposals
from aios.skill_proposals.skill_proposal_rule import SkillProposalRule
from aios.skill_proposals.skill_proposer import SkillProposer
from aios.storages.readable_artifacts import ReadableArtifacts
from aios.tools.agent_starter_slot import AgentStarterSlot
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.ai_image_mark import AiImageMark
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.ask_human_tool import AskHumanTool
from aios.tools.collection_access_guard import CollectionAccessGuard
from aios.tools.config_change_approval_rule import ConfigChangeApprovalRule
from aios.tools.config_delete_tool import ConfigDeleteTool
from aios.tools.config_editor import ConfigEditor
from aios.tools.config_get_tool import ConfigGetTool
from aios.tools.config_list_tool import ConfigListTool
from aios.tools.config_put_tool import ConfigPutTool
from aios.tools.connector_input_slot import ConnectorInputSlot
from aios.tools.conversation_search_tool import ConversationSearchTool
from aios.tools.create_artifact_tool import CreateArtifactTool
from aios.tools.create_image_tool import CreateImageTool
from aios.tools.create_spreadsheet_tool import CreateSpreadsheetTool
from aios.tools.data_access_approval_rule import DataAccessApprovalRule
from aios.tools.data_delete_tool import DataDeleteTool
from aios.tools.data_get_tool import DataGetTool
from aios.tools.data_list_collections_tool import DataListCollectionsTool
from aios.tools.data_put_tool import DataPutTool
from aios.tools.data_query_tool import DataQueryTool
from aios.tools.file_delete_tool import FileDeleteTool
from aios.tools.file_list_tool import FileListTool
from aios.tools.file_read_tool import FileReadTool
from aios.tools.file_write_tool import FileWriteTool
from aios.tools.goal_approval_rule import GoalApprovalRule
from aios.tools.goal_create_tool import GoalCreateTool
from aios.tools.goal_get_tool import GoalGetTool
from aios.tools.goal_list_tool import GoalListTool
from aios.tools.goal_update_tool import GoalUpdateTool
from aios.tools.knowledge_access_approval_rule import KnowledgeAccessApprovalRule
from aios.tools.knowledge_search_tool import KnowledgeSearchTool
from aios.tools.memory_stamp import MemoryStamp
from aios.tools.message_footer import MessageFooter
from aios.tools.message_recipients import MessageRecipients
from aios.tools.message_routes import MessageRoutes
from aios.tools.nothing_to_report_tool import NothingToReportTool
from aios.tools.propose_skill_tool import ProposeSkillTool
from aios.tools.quiet_run_approval_rule import QuietRunApprovalRule
from aios.tools.read_logs_tool import ReadLogsTool
from aios.tools.remote_agents_slot import RemoteAgentsSlot
from aios.tools.run_agent_approval_rule import RunAgentApprovalRule
from aios.tools.run_agent_tool import RunAgentTool
from aios.tools.run_python_tool import RunPythonTool
from aios.tools.run_remote_agent_tool import RunRemoteAgentTool
from aios.tools.run_workflow_approval_rule import RunWorkflowApprovalRule
from aios.tools.run_workflow_tool import RunWorkflowTool
from aios.tools.script_outputs import ScriptOutputs
from aios.tools.script_workbook import ScriptWorkbook
from aios.tools.send_message_approval_rule import SendMessageApprovalRule
from aios.tools.send_message_tool import SendMessageTool
from aios.tools.send_webhook_approval_rule import SendWebhookApprovalRule
from aios.tools.send_webhook_tool import SendWebhookTool
from aios.tools.spreadsheet_writer import SpreadsheetWriter
from aios.tools.storage_access_approval_rule import StorageAccessApprovalRule
from aios.tools.storage_write_content import StorageWriteContent
from aios.tools.wait_tool import WaitTool
from aios.tools.workflows_slot import WorkflowsSlot


class ToolsContainer(containers.DeclarativeContainer):
    """A new tool is one provider here and an entry in `server`; if it needs a
    say in approvals, its rule goes into `approval_rules`."""

    users = providers.Dependency()
    languages = providers.Dependency(default=None)
    teams = providers.Dependency(default=None)
    authorizer = providers.Dependency()
    senders = providers.Dependency()
    webhooks = providers.Dependency()
    webhook_poster = providers.Dependency()
    recorder = providers.Dependency()
    opener = providers.Dependency()
    conversations = providers.Dependency()
    # Whether the asker could approve a configuration change themselves: built by
    # the web console, after this container (`ApplicationContainer`).
    config_change_check = providers.Dependency(default=lambda: None)
    approvals = providers.Dependency()
    registry = providers.Dependency()
    ids = providers.Dependency()
    clock = providers.Dependency()
    log_reader = providers.Dependency()
    agents = providers.Dependency()
    audience = providers.Dependency()
    skills = providers.Dependency()
    connectors = providers.Dependency()
    secret_extractor = providers.Dependency(default=None)
    code_library = providers.Dependency(default=None)
    artifact_publisher = providers.Dependency()
    conversation_files = providers.Dependency()
    image_generator = providers.Dependency()
    image_settings = providers.Dependency()
    image_prices = providers.Dependency(default=None)  # `ImagePriceList`
    service_charges = providers.Dependency(default=None)  # `ServiceCharges`
    spend_check = providers.Dependency(default=None)  # `ServiceSpendCheck`: budgets
    permissions = providers.Dependency()
    workflows = providers.Dependency()
    ai_notice = providers.Dependency(default=lambda: AiNoticeConfig())
    python_config = providers.Dependency(default=lambda: PythonConfig())
    wasi_python = providers.Dependency()  # the folder `WasiPython` runs from
    quiet_verdicts = providers.Dependency()  # shared with the triggers
    # The parts of `SkillProposalsContainer`, and its settings.
    approval_store = providers.Dependency()  # the approvals collection
    skill_proposals = providers.Dependency()  # the collection
    skill_proposals_config = providers.Dependency()
    skill_proposal_switch = providers.Dependency()
    skill_proposal_screen = providers.Dependency()
    skill_proposal_preview = providers.Dependency()
    skill_proposal_notifier = providers.Dependency()
    knowledge_access = providers.Dependency()
    knowledge_search = providers.Dependency()
    storage_access = providers.Dependency()
    storage_files = providers.Dependency()
    storage_reader = providers.Dependency()
    storage_links = providers.Dependency()
    artifact_store = providers.Dependency()
    goals = providers.Dependency()  # the collection
    goal_book = providers.Dependency()
    goal_access = providers.Dependency()
    goal_owners = providers.Dependency()
    goal_text = providers.Dependency()
    goal_runs = providers.Dependency()  # `TriggerRunLog`: the follow-ups' records
    # The standing rules ("allow from now on"): they may skip the question before an
    # agent or a workflow starts, whose category has an `allow` of its own.
    allow_rules = providers.Dependency(default=providers.Object(None))
    allow_rule_uses = providers.Dependency(default=providers.Object(None))

    agent_catalog = providers.Singleton(AgentCatalog, agents=agents, audience=audience)
    guard = providers.Singleton(CollectionAccessGuard, registry=registry, permissions=permissions)

    recipients = providers.Singleton(MessageRecipients, users=users, teams=teams)
    message_routes = providers.Singleton(MessageRoutes, senders=senders)
    send_message = providers.Singleton(
        SendMessageTool,
        recipients=recipients,
        senders=senders,
        recorder=recorder,
        opener=opener,
        footer=providers.Singleton(MessageFooter, notice=ai_notice),
        users=users,
        languages=languages,
        routes=message_routes,
    )
    send_webhook = providers.Singleton(
        SendWebhookTool, destinations=webhooks, poster=webhook_poster, recorder=recorder
    )
    ask_human = providers.Singleton(AskHumanTool, approvals=approvals)
    data_list_collections = providers.Singleton(DataListCollectionsTool, guard=guard)
    data_query = providers.Singleton(DataQueryTool, guard=guard)
    data_get = providers.Singleton(DataGetTool, guard=guard)
    data_put = providers.Singleton(
        DataPutTool,
        guard=guard,
        ids=ids,
        stamps=providers.List(providers.Singleton(MemoryStamp, clock=clock)),
    )
    data_delete = providers.Singleton(DataDeleteTool, guard=guard)
    # Its own catalogs over the collections: the agents container needs the tool
    # names first, so it cannot hand its catalogs in here.
    config_editor = providers.Singleton(
        ConfigEditor,
        agents=agent_catalog,
        skills=providers.Singleton(SkillCatalog, skills=skills),
        connectors=connectors,
        secrets=secret_extractor,
        code=code_library,
    )
    config_list = providers.Singleton(ConfigListTool, editor=config_editor)
    config_get = providers.Singleton(ConfigGetTool, editor=config_editor)
    config_put = providers.Singleton(ConfigPutTool, editor=config_editor)
    config_delete = providers.Singleton(ConfigDeleteTool, editor=config_editor)
    read_logs = providers.Singleton(ReadLogsTool, reader=log_reader, clock=clock)
    conversation_search = providers.Singleton(
        ConversationSearchTool, conversations=conversations, recorder=recorder, clock=clock
    )
    create_artifact = providers.Singleton(
        CreateArtifactTool, publisher=artifact_publisher, mark=providers.Singleton(AiContentMark)
    )
    create_spreadsheet = providers.Singleton(
        CreateSpreadsheetTool,
        publisher=artifact_publisher,
        writer=providers.Singleton(SpreadsheetWriter),
    )
    # Connected to the `ConnectorInputFetcher` at start (`ConnectorInputBinding`).
    connector_inputs = providers.Singleton(ConnectorInputSlot)
    run_python = providers.Singleton(
        RunPythonTool,
        sandbox=providers.Singleton(
            PythonSandbox,
            runtime=providers.Singleton(WasiPython, root=wasi_python),
            config=python_config,
        ),
        fetcher=connector_inputs,
        outputs=providers.Singleton(
            ScriptOutputs,
            publisher=artifact_publisher,
            workbook=providers.Singleton(ScriptWorkbook),
            mark=providers.Singleton(AiContentMark),
        ),
        config=python_config,
    )
    create_image = providers.Singleton(
        CreateImageTool,
        generator=image_generator,
        settings=image_settings,
        files=conversation_files,
        publisher=artifact_publisher,
        mark=providers.Singleton(AiImageMark),
        prices=image_prices,
        charges=service_charges,
        spend=spend_check,
    )
    # Connected to the runners at start (`RemoteAgentsBinding`).
    remote_agents = providers.Singleton(RemoteAgentsSlot)
    run_remote_agent = providers.Singleton(RunRemoteAgentTool, agents=remote_agents)
    # Connected to the workflow runner at start (`WorkflowsBinding`).
    workflow_starter = providers.Singleton(WorkflowsSlot)
    run_workflow = providers.Singleton(
        RunWorkflowTool, workflows=workflows, starter=workflow_starter, audience=audience
    )
    # Connected to the gateway at start (`AgentStarterBinding`).
    agent_starter = providers.Singleton(AgentStarterSlot)
    run_agent = providers.Singleton(RunAgentTool, agents=agent_catalog, starter=agent_starter)
    wait = providers.Singleton(WaitTool)
    nothing_to_report = providers.Singleton(NothingToReportTool, verdicts=quiet_verdicts)
    propose_skill = providers.Singleton(
        ProposeSkillTool,
        proposer=providers.Singleton(
            SkillProposer,
            skills=providers.Singleton(SkillCatalog, skills=skills),
            agents=agent_catalog,
            proposals=skill_proposals,
            open_proposals=providers.Singleton(
                OpenSkillProposals,
                proposals=skill_proposals,
                approvals=approval_store,
                service=approvals,
                config=skill_proposals_config,
                clock=clock,
            ),
            screen=skill_proposal_screen,
            preview=skill_proposal_preview,
            approvals=approvals,
            notifier=skill_proposal_notifier,
            config=skill_proposals_config,
            clock=clock,
            ids=ids,
        ),
    )
    search_knowledge = providers.Singleton(
        KnowledgeSearchTool,
        access=knowledge_access,
        search=knowledge_search,
        charges=service_charges,
    )
    file_list = providers.Singleton(FileListTool, access=storage_access, files=storage_files)
    file_read = providers.Singleton(FileReadTool, access=storage_access, reader=storage_reader)
    file_write = providers.Singleton(
        FileWriteTool,
        access=storage_access,
        files=storage_files,
        artifacts=providers.Singleton(
            ReadableArtifacts, artifacts=artifact_store, conversations=conversations
        ),
        content=providers.Singleton(
            StorageWriteContent,
            text_mark=providers.Singleton(AiContentMark),
            image_mark=providers.Singleton(AiImageMark),
        ),
        links=storage_links,
    )
    file_delete = providers.Singleton(FileDeleteTool, access=storage_access, files=storage_files)

    goal_create = providers.Singleton(
        GoalCreateTool, book=goal_book, owners=goal_owners, agents=agents
    )
    goal_update = providers.Singleton(
        GoalUpdateTool,
        goals=goals,
        book=goal_book,
        access=goal_access,
        text=goal_text,
        agents=agents,
    )
    goal_list = providers.Singleton(GoalListTool, goals=goals, access=goal_access, text=goal_text)
    goal_get = providers.Singleton(
        GoalGetTool, goals=goals, access=goal_access, text=goal_text, runs=goal_runs
    )

    server = providers.Singleton(
        AiosToolServer,
        tools=providers.List(
            send_message,
            send_webhook,
            ask_human,
            data_list_collections,
            data_query,
            data_get,
            data_put,
            data_delete,
            config_list,
            config_get,
            config_put,
            config_delete,
            read_logs,
            conversation_search,
            create_artifact,
            create_spreadsheet,
            create_image,
            run_python,
            run_remote_agent,
            run_workflow,
            run_agent,
            wait,
            nothing_to_report,
            propose_skill,
            search_knowledge,
            file_list,
            file_read,
            file_write,
            file_delete,
            goal_create,
            goal_update,
            goal_list,
            goal_get,
        ),
    )

    approval_rules = providers.List(
        providers.Singleton(
            SendMessageApprovalRule,
            recipients=recipients,
            authorizer=authorizer,
            routes=message_routes,
        ),
        providers.Singleton(SendWebhookApprovalRule, destinations=webhooks),
        providers.Singleton(DataAccessApprovalRule, registry=registry, permissions=permissions),
        providers.Singleton(
            ConfigChangeApprovalRule, editor=config_editor, check=config_change_check
        ),
        providers.Singleton(
            LiftableRule.around,
            rule=providers.Singleton(
                RunWorkflowApprovalRule, workflows=workflows, audience=audience
            ),
            rules=allow_rules,
            uses=allow_rule_uses,
        ),
        providers.Singleton(QuietRunApprovalRule, conversations=conversations),
        providers.Singleton(SkillProposalRule, agents=agent_catalog, switch=skill_proposal_switch),
        providers.Singleton(KnowledgeAccessApprovalRule, access=knowledge_access),
        providers.Singleton(StorageAccessApprovalRule, access=storage_access),
        providers.Singleton(GoalApprovalRule, owners=goal_owners, conversations=conversations),
        providers.Singleton(
            LiftableRule.around,
            rule=providers.Singleton(
                RunAgentApprovalRule,
                agents=agent_catalog,
                conversations=conversations,
                permissions=permissions,
            ),
            rules=allow_rules,
            uses=allow_rule_uses,
        ),
    )
