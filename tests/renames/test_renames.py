from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from aios.config.config_yaml_editor import ConfigYamlEditor
from aios.config_repo.front_matter_layout import FrontMatterLayout
from aios.config_repo.git_document_store import GitDocumentStore
from aios.config_repo.git_repository import GitRepository
from aios.config_repo.yaml_layout import YamlLayout
from aios.entities.agents.agent import Agent
from aios.entities.connectors.connector import Connector
from aios.entities.skills.skill import Skill
from aios.entities.triggers.trigger import Trigger
from aios.entities.webhooks.webhook_destination import WebhookDestination
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.renames.agent_references import AgentReferences
from aios.renames.permission_references import PermissionReferences
from aios.renames.rename_error import RenameError
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_service import RenameService
from aios.renames.run_references import RunReferences
from aios.renames.trigger_references import TriggerReferences
from aios.renames.workflow_references import WorkflowReferences
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.storage.json_file_document_store import JsonFileDocumentStore
from aios.web.aios_yaml_file import AiosYamlFile


class Renames:
    def __init__(self, tmp_path: Path) -> None:
        self.repo = GitRepository(tmp_path / "config")
        self.repo.init()
        self.store = GitDocumentStore(
            self.repo,
            {
                "agents": FrontMatterLayout("agents/{id}.md", "prompt"),
                "skills": FrontMatterLayout("skills/{id}/SKILL.md", "content", name_in_head=True),
                "connectors": YamlLayout("connectors"),
                "triggers": YamlLayout("triggers"),
                "webhooks": YamlLayout("webhooks"),
                "workflows": YamlLayout("workflows"),
            },
            JsonFileDocumentStore(tmp_path / "data"),
        )

        def c(name: str, entity: type) -> Collection:  # type: ignore[type-arg]
            return Collection(CollectionDefinition(name=name, entity=entity), self.store)

        self.agents: Collection[Agent] = c("agents", Agent)
        self.skills: Collection[Skill] = c("skills", Skill)
        self.connectors: Collection[Connector] = c("connectors", Connector)
        self.triggers: Collection[Trigger] = c("triggers", Trigger)
        self.webhooks: Collection[WebhookDestination] = c("webhooks", WebhookDestination)
        self.workflows: Collection[Workflow] = c("workflows", Workflow)
        self.runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-runs", entity=WorkflowRun), InMemoryDocumentStore()
        )
        self.config = tmp_path / "aios.yaml"
        self.config.write_text(
            "timezone: Europe/Zurich\n"
            "permissions:\n  mcp__cal__delete: ask\n  data:memories: write\n"
        )
        self.service = RenameService(
            self.store,
            {
                RenameKind.AGENT: self.agents,
                RenameKind.SKILL: self.skills,
                RenameKind.CONNECTOR: self.connectors,
                RenameKind.WEBHOOK: self.webhooks,
                RenameKind.WORKFLOW: self.workflows,
            },
            [
                WorkflowReferences(self.workflows),
                TriggerReferences(self.triggers),
                RunReferences(self.runs),
                AgentReferences(self.agents),
                PermissionReferences(AiosYamlFile(self.config), ConfigYamlEditor()),
            ],
        )

    async def setup(self) -> "Renames":
        await self.skills.put(Skill(id="style", description="Style", content="Write short."))
        (self.repo.root / "skills" / "style" / "notes.md").write_text("more")
        self.repo.commit(["skills/style/notes.md"], "notes", _Author())
        await self.connectors.put(Connector(id="cal", config={"command": "cal"}))
        await self.agents.put(
            Agent(
                id="planner",
                description="Plans",
                prompt="Use the cal connector and the style skill.",
                skills=["style"],
                connectors={"cal": None},
                permissions={"mcp__cal__delete": "deny"},
            )
        )
        await self.triggers.put(
            Trigger(
                id="t1", name="brief", prompt="", workflow="daily", cron=["0 7 * * *"], user_id="u"
            )
        )
        await self.triggers.put(
            Trigger(
                id="t2",
                name="plan",
                prompt="plan",
                agent="planner",
                cron=["0 7 * * *"],
                user_id="u",
            )
        )
        await self.workflows.put(
            Workflow.model_validate(
                {"id": "daily", "steps": [{"id": "a", "agent": "planner", "prompt": "go"}]}
            )
        )
        await self.workflows.put(
            Workflow.model_validate({"id": "outer", "steps": [{"id": "call", "workflow": "daily"}]})
        )
        return self


class _Author:
    name = "t"
    email = "t@example.com"


async def test_an_agent_is_renamed_with_its_triggers_and_workflow_steps(tmp_path) -> None:
    r = await Renames(tmp_path).setup()
    preview = r.service.preview(RenameKind.AGENT, "planner")
    assert set(preview.uses) == {"workflow daily (1 step)", "trigger plan"}
    await r.service.rename(RenameKind.AGENT, "planner", "organiser")
    assert r.agents.get("planner") is None and r.agents.get("organiser") is not None
    assert (r.repo.root / "agents" / "organiser.md").is_file()
    assert not (r.repo.root / "agents" / "planner.md").exists()
    assert r.triggers.get("t2").agent == "organiser"  # type: ignore[union-attr]
    assert r.workflows.get("daily").steps[0].agent == "organiser"  # type: ignore[union-attr]
    assert r.repo.log("agents/organiser.md")[0]["subject"] == "Rename agent planner to organiser"


async def test_a_skill_moves_with_its_folder(tmp_path) -> None:
    r = await Renames(tmp_path).setup()
    report = await r.service.rename(RenameKind.SKILL, "style", "tone")
    assert (r.repo.root / "skills" / "tone" / "notes.md").read_text() == "more"
    assert not (r.repo.root / "skills" / "style").exists()
    assert r.agents.get("planner").skills == ["tone"]  # type: ignore[union-attr]
    assert "the prompt of agent planner" in report.mentions


async def test_a_connector_takes_its_grants_and_permissions_along(tmp_path) -> None:
    r = await Renames(tmp_path).setup()
    await r.service.rename(RenameKind.CONNECTOR, "cal", "calendar")
    planner = r.agents.get("planner")
    assert planner is not None
    assert planner.connectors == {"calendar": None}
    assert planner.permissions == {"mcp__calendar__delete": "deny"}
    config = yaml.safe_load(r.config.read_text())
    assert config["permissions"] == {"mcp__calendar__delete": "ask", "data:memories": "write"}
    assert config["timezone"] == "Europe/Zurich"


async def test_a_workflow_is_renamed_in_triggers_and_calling_workflows(tmp_path) -> None:
    r = await Renames(tmp_path).setup()
    now = datetime.now(UTC)
    await r.runs.put(
        WorkflowRun(
            id="r1",
            workflow="daily",
            definition={},
            user_id="u",
            started_by="test",
            created_at=now,
            updated_at=now,
        )
    )
    await r.service.rename(RenameKind.WORKFLOW, "daily", "morning")
    assert r.triggers.get("t1").workflow == "morning"  # type: ignore[union-attr]
    assert r.workflows.get("outer").steps[0].workflow == "morning"  # type: ignore[union-attr]
    # Its history goes with it.
    assert r.runs.get("r1").workflow == "morning"  # type: ignore[union-attr]


async def test_fixed_names_and_taken_names_are_refused(tmp_path) -> None:
    r = await Renames(tmp_path).setup()
    await r.agents.put(Agent(id="orchestrator", description="o", prompt="o"))
    with pytest.raises(RenameError, match="part of ai-os"):
        await r.service.rename(RenameKind.AGENT, "orchestrator", "boss")
    with pytest.raises(RenameError, match="already"):
        await r.service.rename(RenameKind.WORKFLOW, "daily", "outer")
    with pytest.raises(RenameError, match="no name"):
        await r.service.rename(RenameKind.AGENT, "planner", "Bad Name")
