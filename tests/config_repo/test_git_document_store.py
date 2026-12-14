from datetime import UTC, datetime

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.agents.agent import Agent
from aios.entities.skills.skill import Skill
from aios.entities.triggers.trigger import Trigger
from tests.config_repo.repo_world import RepoWorld


async def test_an_agent_is_a_markdown_file_and_every_change_a_commit(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    CurrentAuthor.set(ChangeAuthor(name="Alice", email="alice@example.com"))
    agent = Agent(id="weather", description="Weather.", prompt="Say the weather.\n", model="haiku")
    await w.agents.put(agent)
    text = (w.root / "agents" / "weather.md").read_text()
    assert text.startswith("---\ndescription: Weather.\nmodel: haiku\n")
    assert text.endswith("---\n\nSay the weather.\n")
    await w.agents.put(agent.model_copy(update={"prompt": "Say it briefly.\n"}))
    await w.agents.put(agent.model_copy(update={"prompt": "Say it briefly.\n"}))  # no change
    log = w.log("agents/weather.md")
    assert [e["subject"] for e in log] == ["agents/weather: update", "agents/weather: add"]
    assert log[0]["author"] == "Alice"
    await w.agents.delete("weather")
    assert w.log("agents/weather.md")[0]["subject"] == "agents/weather: delete"


async def test_files_read_back_into_the_same_documents(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    agent = Agent(
        id="calendar",
        description="Calendar.",
        prompt="Manage it.\n",
        builtin_tools=["WebSearch"],
        connectors={"gcal": None, "aios": ["ask_human"]},
    )
    await w.agents.put(agent)
    await w.skills.put(Skill(id="voice", description="Voice.", content="Be brief.\n"))
    assert (w.root / "skills" / "voice" / "SKILL.md").read_text().startswith("---\nname: voice\n")
    await w.agents.load()
    await w.skills.load()
    assert w.agents.get("calendar") == agent
    assert w.skills.get("voice") == Skill(id="voice", description="Voice.", content="Be brief.\n")


async def test_a_trigger_firing_changes_no_file(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    trigger = Trigger(id="brief", name="brief", prompt="Brief me.", cron=["0 7 * * *"], user_id="u")
    await w.triggers.put(trigger)
    fired = datetime(2026, 11, 2, 7, tzinfo=UTC)
    await w.triggers.put(trigger.model_copy(update={"last_fired_at": fired}))
    assert len(w.log("triggers/brief.yaml")) == 1
    assert "last_fired_at" not in (w.root / "triggers" / "brief.yaml").read_text()
    await w.triggers.load()
    assert w.triggers.get("brief").last_fired_at == fired  # type: ignore[union-attr]


async def test_an_unreadable_file_is_skipped(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "connectors").mkdir()
    (w.root / "connectors" / "bad.yaml").write_text("config: [unclosed\n")
    assert await w.store.list("connectors") == []


async def test_a_failed_rename_on_a_network_share_never_loses_aios_yaml(
    tmp_path, monkeypatch
) -> None:
    from pathlib import Path

    from aios.web.aios_yaml_file import AiosYamlFile

    w = RepoWorld(tmp_path)
    w.repo.init()
    yaml_file = AiosYamlFile(w.root / "aios.yaml", w.store)
    await yaml_file.write("timezone: UTC\nweb:\n  auth:\n    mode: password\n")

    def smb_replace(self: Path, target: Path) -> Path:
        # Linux's SMB client: the target is removed, then the rename is refused.
        Path(target).unlink(missing_ok=True)
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "replace", smb_replace)
    await yaml_file.write("timezone: Europe/Zurich\nweb:\n  auth:\n    mode: password\n")
    assert "Europe/Zurich" in (w.root / "aios.yaml").read_text()
    assert not (w.root / ".aios.yaml.tmp").exists()
    assert "Europe/Zurich" in (w.repo.show("HEAD", "aios.yaml") or "")


async def test_aios_yaml_missing_on_disk_reads_as_committed_not_as_empty(tmp_path) -> None:
    from aios.web.aios_yaml_file import AiosYamlFile

    w = RepoWorld(tmp_path)
    w.repo.init()
    yaml_file = AiosYamlFile(w.root / "aios.yaml", w.store)
    await yaml_file.write("web:\n  auth:\n    mode: password\n")
    (w.root / "aios.yaml").unlink()
    assert yaml_file.read() == "web:\n  auth:\n    mode: password\n"
