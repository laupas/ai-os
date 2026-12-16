from aios.agents.agent_grant_rule import AgentGrantRule
from aios.approvals.kept_rule import KeptRule
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.bootstrap.application import Application
from aios.bootstrap.application_container import ApplicationContainer
from aios.connectors.code_connector_approval_rule import CodeConnectorApprovalRule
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
