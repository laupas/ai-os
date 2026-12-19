from pathlib import Path

import yaml

from aios.agents.agent_catalog import AgentCatalog
from aios.config.store_config import TEMPLATES
from aios.config_repo.front_matter_layout import FrontMatterLayout
from aios.entities.agents.agent import Agent
from aios.store.builtin_source import BuiltinSource
from aios.store.builtin_sync import BuiltinSync
from aios.store.store_documents import StoreDocuments
from aios.store.store_kind import StoreKind
from aios.store.store_ref import StoreRef
from aios.store.store_source_reader import StoreSourceReader
from aios.store.store_update_watch import AIOS
from tests.web.console import Console

LAYOUT = FrontMatterLayout("agents/{id}.md", "prompt")
SHIPPED = Path(__file__).parents[2] / "builtin"


def _ref(agent: str) -> StoreRef:
    return StoreRef(kind=StoreKind.AGENT, id=agent)


def _doc(c: Console, agent: str, **changes: object) -> dict:
    """The agent as the test console holds it, changed: what a version ships."""
    held = c.agent_world.agents.get(agent)
    assert held is not None
    return {**held.model_dump(mode="json"), **changes}


def _builtin(root: Path, shipped: dict[str, tuple[str, dict]], history: dict) -> BuiltinSource:
    """A built-in source: each agent at a version, and the history of what shipped."""
    (root / "agents").mkdir(parents=True, exist_ok=True)
    (root / "store.yaml").write_text("name: ai-os\n")
    for agent, (version, document) in shipped.items():
        text = LAYOUT.render({**document, "store": {"version": version}})
        (root / "agents" / f"{agent}.md").write_text(text)
    (root / "history.yaml").write_text(yaml.safe_dump(history))
    return BuiltinSource(root, StoreSourceReader())


def _sync(c: Console, builtin: BuiltinSource, sources: list[str] | None = None) -> BuiltinSync:
    return BuiltinSync(
        builtin, c.store_installer, c.store_updater, c.repo_world.store, lambda: sources or []
    )


async def test_a_missing_agent_is_installed_and_recorded(tmp_path) -> None:
    async with Console(tmp_path) as c:
        triggers = {"id": "triggers", "description": "T.", "prompt": "Run.\n", "permissions": {}}
        builtin = _builtin(tmp_path / "builtin", {"triggers": ("1.0.0", triggers)}, {})
        await _sync(c, builtin).run()
        assert c.agent_world.agents.get("triggers") is not None
        record = c.store_installer.installs.get(_ref("triggers"))
        assert record is not None and (record.source, record.version) == (
            BuiltinSource.URL,
            "1.0.0",
        )
        assert c.store_installer.installs.bases.get(_ref("triggers")) is not None


async def test_one_still_as_shipped_is_recorded_and_brought_up_to_date(tmp_path) -> None:
    async with Console(tmp_path) as c:
        old = _doc(c, "orchestrator")
        new = _doc(c, "orchestrator", prompt="You orchestrate, better.\n")
        history = {"agent:orchestrator": [{"version": "0.1", "document": old}]}
        builtin = _builtin(tmp_path / "builtin", {"orchestrator": ("1.0.0", new)}, history)
        await _sync(c, builtin).run()
        agent = c.agent_world.agents.get("orchestrator")
        assert agent is not None and agent.prompt == "You orchestrate, better.\n"
        assert c.store_installer.installs.get(_ref("orchestrator")).version == "1.0.0"  # type: ignore[union-attr]


async def test_one_changed_here_is_recorded_but_left_alone(tmp_path) -> None:
    async with Console(tmp_path) as c:
        other = _doc(c, "messenger", prompt="Something else.\n")
        new = _doc(c, "messenger", prompt="You send messages, well.\n")
        history = {"agent:messenger": [{"version": "0.1", "document": other}]}
        builtin = _builtin(tmp_path / "builtin", {"messenger": ("1.0.0", new)}, history)
        await _sync(c, builtin).run()
        agent = c.agent_world.agents.get("messenger")
        assert agent is not None and agent.prompt == "You send messages.\n"
        assert c.store_installer.installs.get(_ref("messenger")).version == "0"  # type: ignore[union-attr]
        assert c.store_installer.installs.bases.get(_ref("messenger")) is None


async def test_a_new_version_keeps_what_was_changed_here_and_a_clash_waits(tmp_path) -> None:
    async with Console(tmp_path) as c:
        lines = "One.\nTwo.\nThree.\nFour.\nFive.\n"
        first = _doc(c, "orchestrator", prompt=lines)
        agents = c.agent_world.agents
        # Recorded at 1.0.0 as shipped, then changed here.
        async with c.repo_world.store.batch("recorded"):
            await c.store_installer.installs.link(
                _ref("orchestrator"), BuiltinSource.URL, "1.0.0", first, AIOS
            )
        await agents.save(
            Agent.model_validate({**first, "prompt": lines.replace("One.", "One, mine.")})
        )
        root = tmp_path / "builtin"

        second = {**first, "prompt": lines.replace("Five.", "Five, shipped.")}
        await _sync(c, _builtin(root, {"orchestrator": ("1.1.0", second)}, {})).run()
        merged = "One, mine.\nTwo.\nThree.\nFour.\nFive, shipped.\n"
        assert agents.get("orchestrator").prompt == merged  # type: ignore[union-attr]

        third = {**second, "prompt": second["prompt"].replace("One.", "One, shipped.")}
        await _sync(c, _builtin(root, {"orchestrator": ("1.2.0", third)}, {})).run()
        assert agents.get("orchestrator").prompt == merged  # type: ignore[union-attr]
        assert c.store_installer.installs.get(_ref("orchestrator")).version == "1.1.0"  # type: ignore[union-attr]


async def test_what_moved_to_the_templates_is_recorded_from_there_when_still_as_shipped(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        skill = c.skills.get("message-style")
        assert skill is not None
        history = {
            "skill:message-style": [{"version": "1.0.0", "document": skill.model_dump(mode="json")}]
        }
        builtin = _builtin(tmp_path / "builtin", {}, history)
        ref = StoreRef(kind=StoreKind.SKILL, id="message-style")
        await _sync(c, builtin, sources=[]).run()
        assert c.store_installer.installs.get(ref) is None  # the templates are not a source here
        await _sync(c, builtin, sources=[TEMPLATES]).run()
        record = c.store_installer.installs.get(ref)
        assert record is not None and (record.source, record.version) == (TEMPLATES, "1.0.0")


def test_the_shipped_agents_are_the_fixed_ones_and_each_version_is_in_the_history() -> None:
    builtin = BuiltinSource(SHIPPED, StoreSourceReader())
    listing = builtin.listing()
    assert listing.problems == [] and listing.error is None
    assert {i.id for i in listing.items if i.kind is StoreKind.AGENT} == set(AgentCatalog.FIXED)
    assert {i.id for i in listing.items if i.kind is StoreKind.SKILL} == {"goals"}
    history = builtin.history()
    for item in listing.items:
        # Changing a shipped agent means a new version, and that version in the
        # history: otherwise no installation would ever be offered it.
        shipped = {e.version: e.document for e in history[item.ref]}
        assert item.meta.version in shipped, f"{item.id} {item.meta.version} is not in history.yaml"
        assert StoreDocuments.normal(
            item.kind, shipped[item.meta.version]
        ) == StoreDocuments.normal(item.kind, item.document), (
            f"{item.id} changed: give it a new version and add it to history.yaml"
        )


async def test_the_goals_skill_comes_with_ai_os(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _sync(c, BuiltinSource(SHIPPED, StoreSourceReader())).run()

        skill = c.skill_store.get("goals")
        assert skill is not None and "goal_update" in skill.content
        record = c.store_installer.installs.get(StoreRef(kind=StoreKind.SKILL, id="goals"))
        assert record is not None and record.source == BuiltinSource.URL
