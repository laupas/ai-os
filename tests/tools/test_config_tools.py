import json
from pathlib import Path

import pytest

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.connectors.connector import Connector
from aios.entities.skills.skill import Skill
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tools.config_change_approval_rule import ConfigChangeApprovalRule
from aios.tools.config_change_check import ConfigChangeCheck
from aios.tools.config_editor import ConfigEditor
from aios.tools.tool_error import ToolError
from tests.agents.agent_world import AgentWorld

CONFIGURATOR = AgentCatalog.CONFIGURATOR
EXAMPLES = Path(__file__).parents[2] / "examples" / "code-connectors"


def _editor(w: AgentWorld) -> ConfigEditor:
    skills: Collection[Skill] = Collection(
        CollectionDefinition(name="skills", entity=Skill), InMemoryDocumentStore()
    )
    return ConfigEditor(w.agents, SkillCatalog(skills), w.connector_store)


def _call(tool: str, agent: str | None = CONFIGURATOR, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=f"mcp__aios__{tool}",
        tool_input=tool_input,
        user=User(id="alice", name="Alice"),
        conversation_id="c",
        agent=agent,
    )


def test_only_the_configurator_may_use_the_config_tools(tmp_path) -> None:
    rule = ConfigChangeApprovalRule(_editor(AgentWorld(tmp_path)))
    for agent in ("orchestrator", "triggers", None):
        decision = rule.evaluate(_call("config_list", agent=agent, kind="agents"))
        assert decision is not None and decision.verdict is PolicyVerdict.DENY
    decision = rule.evaluate(_call("config_list", kind="agents"))
    assert decision is not None and decision.verdict is PolicyVerdict.ALLOW
    assert rule.evaluate(_call("data_put", collection="triggers")) is None


def test_every_change_asks_an_administrator_with_the_document(tmp_path) -> None:
    rule = ConfigChangeApprovalRule(_editor(AgentWorld(tmp_path)))
    put = rule.evaluate(_call("config_put", kind="agents", document={"id": "x", "prompt": "Do X"}))
    assert put is not None and put.verdict is PolicyVerdict.ASK
    assert put.approver_permission is Permission.ADMINISTER
    assert "prompt: Do X" in put.question and "agents" in put.question
    assert put.preview is not None and put.preview.sections[0].format == "yaml"
    assert "Change: new" in put.question
    delete = rule.evaluate(_call("config_delete", kind="skills", name="old"))
    assert delete is not None and delete.verdict is PolicyVerdict.ASK
    assert "Name: old" in delete.question and "Change: deleted" in delete.question
    # Kept on the approval, so its approvers can be judged against the change itself.
    assert put.change == ApprovalChange(
        kind="agents", name="x", action="save", document={"id": "x", "prompt": "Do X"}
    )
    assert delete.change == ApprovalChange(kind="skills", name="old", action="delete")


async def test_a_change_to_an_agent_shows_what_changes(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    editor = _editor(w)
    agent = {"id": "weather", "description": "Weather.", "prompt": "One.\nTwo."}
    await editor.save("agents", agent)
    rule = ConfigChangeApprovalRule(editor)
    changed = {**agent, "prompt": "One.\nThree."}
    put = rule.evaluate(_call("config_put", kind="agents", document=changed))
    assert put is not None and put.preview is not None
    diff, whole = put.preview.sections
    assert diff.format == "diff" and diff.label == "Changes"
    assert "-  Two." in diff.body.splitlines() and "+  Three." in diff.body.splitlines()
    assert whole.format == "yaml" and "Three." in whole.body
    assert ("Change", "+1 −1 lines") in [(f.label, f.value) for f in put.preview.fields]
    delete = rule.evaluate(_call("config_delete", kind="agents", name="weather"))
    assert delete is not None and delete.preview is not None
    gone = delete.preview.sections[0]
    assert gone.label == "Deleted" and "Two." in gone.body


async def test_saves_go_through_the_catalog_checks(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    editor = _editor(w)
    await editor.save("agents", {"id": "weather", "description": "Weather.", "prompt": "Weather."})
    assert w.agents.get("weather") is not None
    with pytest.raises(ToolError, match="lower-case"):
        await editor.save("agents", {"id": "Bad_Name", "description": "x", "prompt": "x"})
    messenger = editor.get("agents", "messenger")
    with pytest.raises(ToolError, match="fixed"):
        await editor.save("agents", {**messenger, "enabled": False})
    with pytest.raises(ToolError, match="fixed"):
        await editor.delete("agents", "orchestrator")
    with pytest.raises(ToolError, match="does not fit"):
        await editor.save("skills", {"id": "s"})


async def test_connectors_are_saved_but_the_builtin_one_is_not(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    editor = _editor(w)
    await editor.save("connectors", {"id": "gcal", "config": {"command": "npx"}})
    assert [c["id"] for c in editor.list("connectors")] == ["gcal"]
    with pytest.raises(ToolError, match="built-in"):
        await editor.save("connectors", {"id": "aios", "config": {}})
    await editor.delete("connectors", "gcal")
    assert w.connector_store.get("gcal") is None


async def test_unknown_kinds_and_names_are_reported(tmp_path) -> None:
    editor = _editor(AgentWorld(tmp_path))
    with pytest.raises(ToolError, match="kind"):
        editor.list("users")
    with pytest.raises(ToolError, match="no agents entry"):
        editor.get("agents", "nobody")
    assert json.dumps(editor.list("agents"))  # plain JSON


def test_the_configurator_is_fixed(tmp_path) -> None:
    assert AgentWorld(tmp_path).agents.is_fixed(CONFIGURATOR)


def test_connector_entity_needs_no_more_than_id_and_config() -> None:
    assert Connector.model_validate({"id": "x", "config": {}}).enabled


async def test_an_agent_cannot_touch_a_locked_setting(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    skills: Collection[Skill] = Collection(
        CollectionDefinition(name="skills", entity=Skill), InMemoryDocumentStore()
    )
    editor = ConfigEditor(
        w.agents, SkillCatalog(skills), w.connector_store, code=CodeConnectorLibrary([EXAMPLES])
    )
    hello = {"code": "hello-world", "settings": {"max_shout_length": 5}}
    with pytest.raises(ToolError, match="in the console"):
        await editor.save("connectors", {"id": "hello", "config": hello})
    await w.connector_store.put(Connector(id="hello", config=hello))

    await editor.save(
        "connectors",
        {"id": "hello", "config": {**hello, "settings": {"max_shout_length": 5, "greeting": "Hi"}}},
    )
    with pytest.raises(ToolError, match="locked.*max_shout_length"):
        await editor.save("connectors", {"id": "hello", "config": {"code": "hello-world"}})
    with pytest.raises(ToolError, match="in the console"):
        await editor.save("connectors", {"id": "hello", "config": {"command": "npx"}})
    with pytest.raises(ToolError, match="locked settings"):
        await editor.delete("connectors", "hello")
    assert w.connector_store.get("hello").config["settings"]["max_shout_length"] == 5  # type: ignore[union-attr]


class _NotYours(ConfigChangeCheck):
    def __init__(self, reason: str | None) -> None:
        self.reason = reason
        self.asked: list[tuple[str, ApprovalChange]] = []

    def why_administrator(self, user: User, change: ApprovalChange) -> str | None:
        self.asked.append((user.id, change))
        return self.reason


def test_whoever_cannot_approve_is_told_why_before_anybody_is_asked(tmp_path) -> None:
    check = _NotYours("available only to your own groups and teams, not: group:owner")
    rule = ConfigChangeApprovalRule(_editor(AgentWorld(tmp_path)), lambda: check)
    document = {"id": "x", "prompt": "Do X", "available_to": ["group:owner"]}
    denied = rule.evaluate(_call("config_put", kind="agents", document=document))
    assert denied is not None and denied.verdict is PolicyVerdict.DENY
    assert "group:owner" in denied.reason and "for_administrator: true" in denied.reason
    assert check.asked == [
        ("alice", ApprovalChange(kind="agents", name="x", action="save", document=document))
    ]
    sent_on = rule.evaluate(
        _call("config_put", kind="agents", document=document, for_administrator=True)
    )
    assert sent_on is not None and sent_on.verdict is PolicyVerdict.ASK
    assert sent_on.approver_permission is Permission.ADMINISTER
    deleted = rule.evaluate(_call("config_delete", kind="skills", name="old"))
    assert deleted is not None and deleted.verdict is PolicyVerdict.DENY


def test_whoever_may_approve_is_asked_at_once(tmp_path) -> None:
    rule = ConfigChangeApprovalRule(_editor(AgentWorld(tmp_path)), lambda: _NotYours(None))
    put = rule.evaluate(_call("config_put", kind="agents", document={"id": "x", "prompt": "X"}))
    assert put is not None and put.verdict is PolicyVerdict.ASK


async def test_a_save_keeps_the_fields_it_leaves_out(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    editor = _editor(w)
    full = {
        "id": "payroll",
        "description": "Payroll.",
        "prompt": "One.",
        "available_to": ["group:power_user"],
        "builtin_tools": ["Read"],
    }
    await editor.save("agents", full)
    # Re-saved with a new prompt only: access and tools stay as they were.
    said = await editor.save(
        "agents", {"id": "payroll", "description": "Payroll.", "prompt": "Two."}
    )
    assert "available_to" in said and "builtin_tools" in said
    agent = w.agents.get("payroll")
    assert agent is not None and agent.prompt == "Two."
    assert agent.available_to == ["group:power_user"] and agent.builtin_tools == ["Read"]
    # Given explicitly, a field is cleared.
    await editor.save(
        "agents", {"id": "payroll", "description": "P.", "prompt": "Two.", "available_to": []}
    )
    agent = w.agents.get("payroll")
    assert agent is not None and agent.available_to == [] and agent.builtin_tools == ["Read"]
    # A new entry stays as written.
    assert editor.completed("agents", {"id": "new", "prompt": "x"}) == {"id": "new", "prompt": "x"}


async def test_the_approval_shows_and_keeps_the_completed_document(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    editor = _editor(w)
    agent = {"id": "payroll", "description": "P.", "prompt": "One.", "available_to": ["group:x"]}
    await editor.save("agents", agent)
    rule = ConfigChangeApprovalRule(editor)
    put = rule.evaluate(
        _call(
            "config_put",
            kind="agents",
            document={"id": "payroll", "description": "P.", "prompt": "Two."},
        )
    )
    assert put is not None and put.preview is not None and put.change is not None
    diff = put.preview.sections[0]
    removed = [line for line in diff.body.splitlines() if line.startswith("-")]
    assert not any("available_to" in line or "group:x" in line for line in removed)
    assert put.change.document is not None
    assert put.change.document["available_to"] == ["group:x"]
