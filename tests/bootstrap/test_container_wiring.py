from aios.admission.admitting_agent_engine import AdmittingAgentEngine
from aios.agents.agent_grant_rule import AgentGrantRule
from aios.approvals.kept_rule import KeptRule
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.bootstrap.application import Application
from aios.bootstrap.application_container import ApplicationContainer
from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.connectors.code_connector_approval_rule import CodeConnectorApprovalRule
from aios.skill_proposals.skill_proposal_rule import SkillProposalRule
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.config_change_approval_rule import ConfigChangeApprovalRule


def test_every_provider_resolves(tmp_path, monkeypatch) -> None:
    (tmp_path / "config.yaml").write_text(
        "channels: [web]\nsenders: [signal, mail]\nowner: {name: Alice}\n"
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
    assert container.approvals.service()._checks() == [  # type: ignore[attr-defined]
        container.web.agent_change_approver(),
        container.goals.approver_check(),
    ]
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
    rules = [type(r._rule) if isinstance(r, KeptRule) else type(r) for r in policy._rules]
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
