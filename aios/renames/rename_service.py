import re
from typing import Any

from pydantic import BaseModel

from aios.agents.agent_catalog import AgentCatalog
from aios.config_repo.git_document_store import GitDocumentStore
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.agents.agent import Agent
from aios.entities.skills.skill import Skill
from aios.entities.triggers.trigger import Trigger
from aios.entities.workflows.workflow import Workflow
from aios.renames.rename_error import RenameError
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.renames.rename_report import RenameReport
from aios.storage.collection import Collection


class RenameService:
    """Renames an agent, skill, connector, webhook destination, workflow or trigger: its
    file in the configuration repository and every reference to it (`parts`), in
    one commit. Text that only mentions the old name (a prompt) is reported, not
    changed: what it means is for a person to decide.

    The fixed agents and ai-os's own connector keep their names. A trigger keeps
    its old name in `aliases`, so its webhook's URL and its recorded usage still
    find it."""

    def __init__(
        self,
        store: GitDocumentStore,
        collections: dict[RenameKind, Collection[Any]],
        parts: list[RenamePart],
    ) -> None:
        self._store = store
        self._collections = collections
        self._parts = parts

    def preview(self, kind: RenameKind, old: str) -> RenameReport:
        self._existing(kind, old)
        return RenameReport(
            uses=[u for part in self._parts for u in part.uses(kind, old)],
            mentions=self._mentions(kind, old),
        )

    async def rename(self, kind: RenameKind, old: str, new: str) -> RenameReport:
        item = self._existing(kind, old)
        if new == old:
            raise RenameError("that is its name already")
        if not kind.pattern.match(new):
            raise RenameError(f"{new!r} is no name for a {kind}")
        if self._collections[kind].get(new) is not None:
            raise RenameError(f"there is a {kind} called {new} already")
        report = self.preview(kind, old)
        async with self._store.batch(f"Rename {kind} {old} to {new}"):
            await self._move(kind, item, new)
            for part in self._parts:
                await part.apply(kind, old, new)
        return report

    def _existing(self, kind: RenameKind, name: str) -> BaseModel:
        if kind is RenameKind.AGENT and name in AgentCatalog.FIXED:
            raise RenameError(f"{name} is part of ai-os and keeps its name")
        if kind is RenameKind.CONNECTOR and name == ConnectorCatalog.BUILTIN:
            raise RenameError(f"{name} is part of ai-os and keeps its name")
        item = self._collections[kind].get(name)
        if item is None:
            raise RenameError(f"no {kind} called {name}")
        return item

    async def _move(self, kind: RenameKind, item: BaseModel, new: str) -> None:
        collection = self._collections[kind]
        old = item.id  # type: ignore[attr-defined]
        if kind is RenameKind.SKILL:
            # Its folder, with whatever files the skill brings, moves whole.
            await self._store.move_folder(f"skills/{old}", f"skills/{new}", "")
        changes: dict[str, object] = {"id": new}
        if isinstance(item, Trigger):
            changes["aliases"] = [*(a for a in item.aliases if a != new), old]
        await collection.put(item.model_copy(update=changes))
        await collection.delete(old)

    def _mentions(self, kind: RenameKind, old: str) -> list[str]:
        """Text that names `old` as a word: prompts, skills, workflow steps."""
        word = re.compile(rf"(?<![\w-]){re.escape(old)}(?![\w-])")
        found = []
        for agent in self._texts(RenameKind.AGENT):
            if isinstance(agent, Agent) and word.search(agent.prompt):
                found.append(f"the prompt of agent {agent.id}")
        for skill in self._texts(RenameKind.SKILL):
            if isinstance(skill, Skill) and skill.id != old and word.search(skill.content):
                found.append(f"skill {skill.id}")
        for workflow in self._texts(RenameKind.WORKFLOW):
            if not isinstance(workflow, Workflow):
                continue
            texts = [s.prompt + " " + s.data for s in workflow.walk()]
            texts += [s.send_message.text for s in workflow.walk() if s.send_message]
            if any(word.search(t) for t in texts):
                found.append(f"steps of workflow {workflow.id}")
        return found

    def _texts(self, kind: RenameKind) -> list[Any]:
        collection = self._collections.get(kind)
        return collection.all() if collection is not None else []
