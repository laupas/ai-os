import yaml

from aios.agents.data_grants import DataGrants
from aios.agents.permissions_migration import PermissionsMigration
from aios.config.app_config import AppConfig
from aios.config_repo.current_author import AIOS
from aios.entities.agents.agent import Agent
from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.configurable_collections import ConfigurableCollections
from aios.web.aios_yaml_file import AiosYamlFile
from tests.config_repo.repo_world import RepoWorld

AIOS_YAML = """\
timezone: UTC
approval:
  always:                  # asked every time
    - mcp__gcal__update_event
  deny:
    - mcp__gmail__trash
  timeout_seconds: 600
collection_access:
  users: read
"""
NONE = {"data:conversations": "none", "data:memories": "none", "data:users": "none"}
READ = {"data:conversations": "read", "data:memories": "read", "data:users": "read"}


def _collections() -> ConfigurableCollections:
    collections = ConfigurableCollections()
    for name, entity, access in (
        ("memories", Memory, AgentAccess.WRITE),
        ("users", User, AgentAccess.WRITE),
        ("conversations", Conversation, AgentAccess.READ),
    ):
        collections.apply(CollectionDefinition(name=name, entity=entity, agent_access=access))
    return collections


def _agent(aios: list[str] | None, **fields: object) -> str:
    head = {"description": "d", "connectors": {"aios": aios} if aios is not None else {}}
    return f"---\n{yaml.safe_dump({**head, **fields})}---\nDo it.\n"


def _older_repository(w: RepoWorld) -> None:
    w.repo.init()
    (w.root / "agents").mkdir()
    files = {
        "memory": _agent(["data_query", "data_put", "conversation_search"]),
        "reader": _agent(["data_query", "data_get"]),
        "weather": _agent(None, approvals={"mcp__wx__*": "ask"}),
        "everything": _agent(None),
    }
    for name, text in files.items():
        (w.root / "agents" / f"{name}.md").write_text(text)
    (w.root / "agents" / "all.md").write_text(
        "---\ndescription: d\nconnectors:\n  aios:\n---\nDo it.\n"
    )
    (w.root / "aios.yaml").write_text(AIOS_YAML)
    w.repo.commit(["agents", "aios.yaml"], "before", AIOS)


def _migration(w: RepoWorld) -> PermissionsMigration:
    return PermissionsMigration(
        w.store, w.agents, AiosYamlFile(w.root / "aios.yaml", w.store), _collections()
    )


async def test_agents_keep_the_data_access_they_had(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(w)
    await w.agents.load()

    await _migration(w).run()

    memory, reader, weather, everything, every_tool = (
        w.agents.get(n) for n in ("memory", "reader", "weather", "everything", "all")
    )
    assert memory is not None and memory.permissions == {}
    assert memory.connectors == {"aios": ["conversation_search"]}
    assert reader is not None and reader.permissions == READ
    assert reader.connectors == {}
    assert weather is not None
    assert weather.permissions == {"mcp__wx__*": "ask", **NONE}
    assert "approvals" not in (w.root / "agents" / "weather.md").read_text()
    assert everything is not None and everything.permissions == NONE
    assert every_tool is not None and every_tool.permissions == {}
    assert every_tool.connectors == {"aios": None}
    assert w.repo.is_clean()


async def test_aios_yaml_names_every_collection_agents_reach(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(w)

    await _migration(w).run()

    data = yaml.safe_load((w.root / "aios.yaml").read_text())
    assert "collection_access" not in data
    assert data["approval"] == {"timeout_seconds": 600}
    assert data["permissions"] == {
        "mcp__gcal__update_event": "ask",
        "mcp__gmail__trash": "deny",
        "data:users": "read",
        "data:memories": "write",
        "data:conversations": "read",
    }
    assert AppConfig.model_validate(data).permissions["data:users"] == "read"


async def test_an_all_collections_setting_becomes_one_per_collection(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "agents").mkdir()
    (w.root / "agents" / "blind.md").write_text(
        _agent(None, permissions={"data:*": "none", "data:users": "read"})
    )
    (w.root / "aios.yaml").write_text("permissions:\n  data:*: read\n  data:users: write\n")
    (w.root / ".aios-migrations.yaml").write_text("- permissions\n")
    w.repo.commit(["agents", "aios.yaml", ".aios-migrations.yaml"], "before", AIOS)
    await w.agents.load()

    await _migration(w).run()

    blind = w.agents.get("blind")
    assert blind is not None
    assert blind.permissions == {
        "data:users": "read",
        "data:memories": "none",
        "data:conversations": "none",
    }
    data = yaml.safe_load((w.root / "aios.yaml").read_text())
    assert data["permissions"] == {
        "data:users": "write",
        "data:conversations": "read",
        "data:memories": "read",
    }


async def test_it_runs_once_so_a_new_agent_inherits(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(w)
    await w.agents.load()
    await _migration(w).run()

    await w.agents.put(Agent(id="fresh", description="d", prompt="p"))
    head = w.repo.head()
    await _migration(w).run()

    assert w.repo.head() == head
    fresh = w.agents.get("fresh")
    assert fresh is not None and fresh.permissions == {}


def test_an_agent_that_sets_a_collection_keeps_its_settings() -> None:
    agent = Agent(
        id="a",
        description="d",
        prompt="p",
        connectors={"aios": ["data_put"]},
        permissions={"data:memories": "read"},
    )
    converted = DataGrants.convert(agent, ["memories", "users"])
    assert converted.permissions == {"data:memories": "read"}
    assert converted.connectors == {}


async def test_a_new_installation_gives_agents_little(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "aios.yaml").write_text("timezone: UTC\n")
    w.repo.commit(["aios.yaml"], "new", AIOS)
    migration = PermissionsMigration(
        w.store,
        w.agents,
        AiosYamlFile(w.root / "aios.yaml", w.store),
        _collections(),
        new_installation=lambda: True,
    )

    await migration.run()

    data = yaml.safe_load((w.root / "aios.yaml").read_text())
    assert data["permissions"] == {
        "data:conversations": "read",
        "data:memories": "write",
        "data:users": "read",
    }


def test_the_builtin_agents_that_write_say_so_themselves() -> None:
    from pathlib import Path

    from aios.store.builtin_source import BuiltinSource
    from aios.store.store_source_reader import StoreSourceReader

    root = Path(__file__).parents[2] / "builtin"
    shipped = {i.id: i.document for i in BuiltinSource(root, StoreSourceReader()).listing().items}
    assert shipped["memory"]["permissions"] == {"data:users": "write"}
    assert shipped["triggers"]["permissions"] == {"data:triggers": "write"}
    assert shipped["ai-os-configurator"]["permissions"] == {"data:triggers": "write"}
