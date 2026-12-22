from aios.admission.admitting_agent_engine import AdmittingAgentEngine
from aios.agents.agent_grant_rule import AgentGrantRule
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.kept_rule import KeptRule
from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.bootstrap.application import Application
from aios.bootstrap.application_container import ApplicationContainer
from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.config.settings import Settings
from aios.config_repo.config_repo_bootstrap import ConfigRepoBootstrap
from aios.connectors.code_connector_approval_rule import CodeConnectorApprovalRule
from aios.skill_proposals.skill_proposal_rule import SkillProposalRule
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.config_change_approval_rule import ConfigChangeApprovalRule


def test_every_provider_resolves(tmp_path, monkeypatch) -> None:
    (tmp_path / "config.yaml").write_text(
        "channels: [web]\nsenders: [signal, mail]\nowner: {name: Alice}\n"
        "web: {auth: {logins: [password, code]}}\n"
    )
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    container = ApplicationContainer()

    assert isinstance(container.application(), Application)
    assert isinstance(container.tools.server(), AiosToolServer)
    assert container.channels.senders().names() == ["signal", "mail"]
    # Mail is a chat channel too since it can receive; without its values it only waits.
    assert [c.name for c in container.channels.directory().enabled()] == ["web", "mail"]
    assert container.mail.inbox() is not None
    assert container.engine.options_factory() is not None
    # A quiet trigger run and `nothing_to_report` hand verdicts through the same object.
    runner = container.triggers.runner()
    assert runner._quiet is container.triggers.quiet()  # type: ignore[attr-defined]
    assert container.triggers.quiet()._verdicts is container.tools.nothing_to_report()._verdicts  # type: ignore[attr-defined]
    assert runner._runs is container.triggers.run_log()  # type: ignore[attr-defined]
    # A skill proposal's answer reaches the one applier, and the tool is offered.
    assert container.approvals.service()._listeners == [  # type: ignore[attr-defined]
        container.skill_proposals.applier()
    ]
    assert "propose_skill" in container.tools.server().tool_names()
    # Handed over late: the approval service is built before the web console.
    judge = container.approvals.service().judge
    assert [type(c).__name__ for c in judge._checks()] == [  # type: ignore[attr-defined]
        "AgentChangeApprover",
        "SkillChangeApprover",
        "ConnectorChangeApprover",
        "TriggerWriteApprover",
        "GoalApproverCheck",
    ]
    assert judge._checks()[0] is container.web.agent_change_approver()  # type: ignore[attr-defined]
    assert judge._checks()[-1] is container.goals.approver_check()  # type: ignore[attr-defined]
    # The configurator asks the same approvers whether whoever asked could approve.
    assert container.tools.config_change_check()() is container.web.config_change_checks()
    # The rights a person acts with count activations, the same everywhere.
    assert container.users.authorizer()._activations is container.users.right_activations()  # type: ignore[attr-defined]
    # One judge for answers, standing rules and batches.
    assert container.approvals.allow_rules()._judge is judge  # type: ignore[attr-defined]
    # A goal's follow-ups run through the one trigger loop, not a scheduler of their own.
    assert container.triggers.loop()._sources == [container.goals.follow_ups()]  # type: ignore[attr-defined]
    assert {"goal_create", "goal_update", "goal_list", "goal_get"} <= set(
        container.tools.server().tool_names()
    )


def test_the_console_gets_the_collections_whose_access_can_change(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    container = ApplicationContainer()
    container.storage.registry()  # builds every collection, as the start does
    defaults = container.storage.collection_overrides().defaults()
    assert "memories" in defaults and "agents" not in defaults


def test_grants_are_checked_before_anyone_is_asked(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    policy = ApplicationContainer().approval_policy.policy()
    rules = [type(_unwrapped(r)) for r in policy._rules]
    assert rules.index(AgentGrantRule) < rules.index(CodeConnectorApprovalRule)
    assert rules.index(CodeConnectorApprovalRule) < rules.index(ConfigChangeApprovalRule)
    # The rules ai-os keeps decide before a tool set to `ask` is put to anyone.
    assert rules.index(ConfigChangeApprovalRule) < rules.index(ToolApprovalRule)
    assert (
        rules.index(AgentGrantRule) < rules.index(SkillProposalRule) < rules.index(ToolApprovalRule)
    )
    assert rules[-1] is ToolApprovalRule


def test_the_permissions_migration_knows_a_new_installation(tmp_path, monkeypatch) -> None:
    from aios.agents.permissions_migration import PermissionsMigration

    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    # As at start: a new data dir gets its first config.yaml, with a login.
    ConfigRepoBootstrap(Settings()).run()
    container = ApplicationContainer()
    [migration] = [
        s for s in container.application()._startup if isinstance(s, PermissionsMigration)
    ]
    assert migration._new_installation() is False
    container.config_repo.initializer().created = True
    assert migration._new_installation() is True


def test_budgets_come_before_admission_and_see_every_metered_turn(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    container = ApplicationContainer()
    budgeted = container.gateway.gateway()._engine  # type: ignore[attr-defined]
    assert isinstance(budgeted, BudgetingAgentEngine)
    assert isinstance(budgeted._inner, AdmittingAgentEngine)  # type: ignore[attr-defined]
    # Work handed to a runner skips the gateway, not the budgets.
    delegated = container.runner_delegation()._engine  # type: ignore[attr-defined]
    assert isinstance(delegated, BudgetingAgentEngine)
    assert delegated._inner is container.usage.metered_engine()  # type: ignore[attr-defined]
    # What is metered goes to the log and then to the budgets.
    metered = container.usage.metered_engine()
    assert metered._usage is container.budgets.sink()  # type: ignore[attr-defined]
    assert container.triggers.runner()._gate is container.budgets.trigger_gate()  # type: ignore[attr-defined]
    assert container.workflows.runner()._gate is container.budgets.workflow_gate()  # type: ignore[attr-defined]
    assert container.tools.create_image()._spend is container.budgets.spend_check()  # type: ignore[attr-defined]


def _unwrapped(rule: ApprovalRule) -> ApprovalRule:
    while isinstance(rule, KeptRule | LiftableRule):
        rule = rule._rule  # type: ignore[attr-defined]
    return rule


def test_standing_rules_decide_alike_in_every_policy(tmp_path, monkeypatch) -> None:
    """The main policy, the MCP server's and the workflows' share the very rules a
    standing rule ("allow from now on") is checked in."""
    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    # As at start: a new data dir gets its first config.yaml, with a login.
    ConfigRepoBootstrap(Settings()).run()
    container = ApplicationContainer()
    ask = container.approval_policy.tool_approval_rule()
    code = container.connectors.approval_rule()
    assert isinstance(ask, LiftableRule) and isinstance(code, LiftableRule)
    assert ask in container.approval_policy.policy()._rules  # type: ignore[attr-defined]
    assert code in container.approval_policy.policy()._rules  # type: ignore[attr-defined]
    assert ask in container.workflows.policy()._rules  # type: ignore[attr-defined]
    from aios.web.routes.mcp_routes import McpRoutes

    [routes] = [r for r in container.web.routes() if isinstance(r, McpRoutes)]
    mcp = routes._tools._connectors._policy._rules  # type: ignore[attr-defined]
    assert ask in mcp and code in mcp
    kept = [_unwrapped(r) for r in container.tools.approval_rules()]
    lifted = [
        type(r._rule)  # type: ignore[attr-defined]
        for r in container.tools.approval_rules()
        if isinstance(r, LiftableRule)
    ]
    assert {t.__name__ for t in lifted} == {"RunAgentApprovalRule", "RunWorkflowApprovalRule"}
    assert len(kept) == len(container.tools.approval_rules())


def test_activations_are_audited_and_rules_live_in_the_configuration_repository(
    tmp_path, monkeypatch
) -> None:
    from aios.audit.audited_document_store import AuditedDocumentStore
    from aios.config_repo.git_document_store import GitDocumentStore
    from aios.storage.agent_access import AgentAccess

    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    storage = ApplicationContainer().storage
    periods = storage.right_activations()
    assert isinstance(periods._store, AuditedDocumentStore)  # type: ignore[attr-defined]
    assert "right-activations" in periods._store._policies  # type: ignore[attr-defined]
    rules = storage.allow_rules()
    assert isinstance(rules._store, GitDocumentStore)  # type: ignore[attr-defined]

    for collection in (rules, periods, storage.approval_batches()):
        assert collection.definition.agent_access is AgentAccess.NONE


def test_every_collection_in_the_configuration_repository_is_reloaded(
    tmp_path, monkeypatch
) -> None:
    """A commit from outside, a branch switch or a restore reloads what is listed:
    a collection kept in the repository but missing there would keep its old
    content until a restart."""
    from aios.config_repo.git_document_store import GitDocumentStore

    monkeypatch.setenv("AIOS_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIOS_SECRETS_KEY", "a test key, long enough for one")
    container = ApplicationContainer()
    in_repo = {
        c.name
        for c in container.storage.registry().all()
        if isinstance(c._store, GitDocumentStore)  # type: ignore[attr-defined]
    }
    reloaded = {c.name for c in container.config_collections()}
    assert in_repo and in_repo <= reloaded, in_repo - reloaded
