import asyncio
from typing import Any

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.catalog_error import CatalogError
from aios.agents.data_grants import DataGrants
from aios.agents.skill_catalog import SkillCatalog
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.config_repo.git_document_store import GitDocumentStore
from aios.connectors.code_connector_library import MANIFEST, CodeConnectorLibrary
from aios.connectors.code_connectors import CODE_KEY, SETTINGS_KEY
from aios.connectors.connector_variable_names import VARIABLES_KEY
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.connectors.connector import Connector
from aios.entities.skills.skill import Skill
from aios.entities.store.store_install_record import StoreInstallRecord
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.user import User
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.storage.configurable_collections import ConfigurableCollections
from aios.store.builtin_source import BuiltinSource
from aios.store.store_error import StoreError
from aios.store.store_install_result import StoreInstallResult
from aios.store.store_installs import StoreInstalls
from aios.store.store_item import StoreItem
from aios.store.store_kind import StoreKind
from aios.store.store_listing import StoreListing
from aios.store.store_plan import StorePlan
from aios.store.store_ref import StoreRef
from aios.store.store_uninstall_result import StoreUninstallResult
from aios.store.store_version import StoreVersion
from aios.variables.secret_extractor import SecretExtractor
from aios.variables.variable_catalog import VariableCatalog

MAX_CODE_FILE = 1024**2
KEPT_CONNECTOR = {"enabled", "sign_in", "shared_fallback", "available_to"}
"""What a connector keeps of its own when it is installed again: who has it, and how.
A code connector of the same code also keeps its settings and variable names
(`_kept_config`): they are the installation's, never the template's."""
KEPT_AGENT = {"enabled", "available_to", "permissions"}
"""What an agent keeps of its own when it is installed again: who has it, whether it
is on, and which tools it asks for. Its grants come from the template."""
KEPT_WORKFLOW = {"enabled", "available_to", "approval"}
"""What a workflow keeps of its own when it is installed again: who may run it,
whether it is on, and whether agents start it unasked."""
SKIPPED = {"__pycache__", ".git", ".venv", "node_modules"}


class StoreInstaller:
    """Installs a store item into the configuration repository, with whatever it
    requires that the installation does not have yet, in one commit.

    Everything goes through the same checks as a save in the console: agents and
    skills through their catalogs, a connector's config through `SecretExtractor`.
    What is installed already is never overwritten as a requirement; the item
    itself only with `replace`, an agent or a connector then keeping who has it
    (`KEPT_AGENT`, `KEPT_CONNECTOR`). A trigger is the installing user's, under a new id.
    A code connector's folder is copied into `code/` only with `trust_code`: it is
    a program that will run on this server.
    """

    def __init__(
        self,
        config_store: GitDocumentStore,
        agents: AgentCatalog,
        skills: SkillCatalog,
        connectors: Collection[Connector],
        triggers: Collection[Trigger],
        variables: VariableCatalog,
        ids: IdGenerator,
        clock: Clock,
        installs: StoreInstalls,
        secrets: SecretExtractor | None = None,
        collections: ConfigurableCollections | None = None,
        workflows: Collection[Workflow] | None = None,
    ) -> None:
        self._workflows = workflows
        self._collections = collections
        self._installs = installs
        self._store = config_store
        self._agents = agents
        self._skills = skills
        self._connectors = connectors
        self._triggers = triggers
        self._variables = variables
        self._ids = ids
        self._clock = clock
        self._secrets = secrets

    def installed(self, item: StoreItem) -> bool:
        """A trigger never is: each install adds one, under an id of its own."""
        return item.kind is not StoreKind.TRIGGER and self._has(item.kind, item.id)

    def record_of(self, item: StoreItem) -> StoreInstallRecord | None:
        """Where the installed item came from; None if it is not installed, or was
        not installed from the Store."""
        return self._installs.get(item.ref) if self.installed(item) else None

    def current(self, ref: StoreRef) -> dict[str, Any] | None:
        """The installed agent or skill as it is here now; None for another kind."""
        match ref.kind:
            case StoreKind.AGENT:
                agent = self._agents.get(ref.id)
                return agent.model_dump(mode="json") if agent else None
            case StoreKind.SKILL:
                skill = self._skills.get(ref.id)
                return skill.model_dump(mode="json") if skill else None
            case _:
                return None

    @property
    def installs(self) -> StoreInstalls:
        return self._installs

    def records(self) -> dict[StoreRef, StoreInstallRecord]:
        """Every item installed from the Store that is still there."""
        return {r: rec for r, rec in self._installs.all().items() if self._has(r.kind, r.id)}

    def copies(self, item: StoreItem) -> list[str]:
        """The ids a connector is installed under besides its own (`StoreConnectorCopy`)."""
        if item.kind is not StoreKind.CONNECTOR:
            return []
        return sorted(
            ref.id
            for ref, record in self.records().items()
            if ref.kind is item.kind and record.copy_of == item.id and record.source == item.source
        )

    def update_available(self, item: StoreItem) -> bool:
        record = self.record_of(item)
        return (
            record is not None
            and record.source == item.source
            and StoreVersion.newer(item.meta.version, record.version)
        )

    def plan(self, listing: StoreListing, item: StoreItem) -> StorePlan:
        install: list[StoreItem] = []
        kept, missing = [], []
        seen = {item.ref}
        todo = list(item.requires())
        while todo:
            ref = todo.pop(0)
            if ref in seen:
                continue
            seen.add(ref)
            found = listing.get(ref)
            if self._has(ref.kind, ref.id):
                kept.append(ref)
            elif found is None:
                missing.append(ref)
            else:
                install.insert(0, found)
                todo.extend(found.requires())
        install.append(item)
        fields = {f.variable: f for i in install for f in i.meta.variables}
        return StorePlan(
            item=item, install=install, kept=kept, missing=missing, variables=list(fields.values())
        )

    async def install(
        self,
        plan: StorePlan,
        user: User,
        values: dict[str, str],
        replace: bool = False,
        trust_code: bool = False,
        overwrite: bool = False,
    ) -> StoreInstallResult:
        """With `overwrite`, an update takes the source's version as it is, dropping
        what was changed here; otherwise it keeps those changes (`StorePlan.merged`)
        and refuses where both changed the same thing (`StorePlan.conflicts`)."""
        item = plan.item
        if self.installed(item) and not replace:
            raise StoreError(f"{item.kind.value} {item.id} is installed already", conflict=True)
        if plan.conflicts and not overwrite:
            raise StoreError(
                f"{item.kind.value} {item.id} was changed here where its new version changes "
                f"it too: {', '.join(plan.conflicts)}. Update it anyway to take the new "
                "version as it is.",
                conflict=True,
            )
        if plan.runs_program and not trust_code:
            raise StoreError("this installs a connector that runs a program on this server")
        files = {
            i.code_name: await asyncio.to_thread(self._code_files, i)
            for i in plan.install
            if i.code_folder is not None
        }
        # Everything is checked before the first write, so a bad item leaves no half
        # install behind: no Variables, no files, no commit. A trigger gets its own
        # id here already.
        prepared = []
        for each in plan.install:
            if each.kind is StoreKind.TRIGGER:
                each = each.model_copy(update={"id": self._ids.new_id(), "copy_of": each.id})
            # The changes made here kept; the record still names the source's version.
            merged = each.ref == item.ref and plan.merged is not None and not overwrite
            wanted = each.model_copy(update={"document": plan.merged}) if merged else each
            prepared.append((each, self._prepare(wanted, user)))
        await self._save_variables(plan, values, user)
        result = StoreInstallResult(
            kept=[str(r) for r in plan.kept],
            missing=[str(r) for r in plan.missing],
            version=item.meta.version,
        )
        async with self._store.batch(f"Store: install {item.kind.value} {item.id}"):
            for name, folder in files.items():
                for path, text in folder.items():
                    await self._store.write_file(f"code/{name}/{path}", text, "")
            recorded = []
            result.installed = [str(i.ref) for i in plan.install]
            for each, entity in prepared:
                result.moved_secrets += await self._put(each, user, entity)
                recorded.append(each)
            await self._installs.record(recorded, user)
        return result

    def unlinked(self, item: StoreItem) -> bool:
        """Whether an item of the same kind and id is here, made by hand or installed
        before installs were recorded: `link` would record it."""
        return self.installed(item) and self._installs.get(item.ref) is None

    async def link(self, item: StoreItem, user: User) -> None:
        """Records the item here of `item`'s kind and id as installed from `item`,
        at its version, without changing it: from then on it shows where it came
        from, and it is offered that source's updates."""
        if not self.unlinked(item):
            what = f"{item.kind.value} {item.id}"
            if not self.installed(item):
                raise StoreError(f"{what} is not installed")
            raise StoreError(f"{what} is linked to the Store already", conflict=True)
        async with self._store.batch(f"Store: link {item.kind.value} {item.id}"):
            await self._installs.record([item], user)

    def used_by(self, ref: StoreRef) -> list[str]:
        """What refers to an installed item: agents granted a connector or a skill,
        triggers that run an agent."""
        match ref.kind:
            case StoreKind.CONNECTOR:
                return [f"agent:{a.id}" for a in self._agents.all() if ref.id in a.connectors]
            case StoreKind.SKILL:
                return [f"agent:{a.id}" for a in self._agents.all() if ref.id in a.skills]
            case StoreKind.AGENT:
                return [f"trigger:{t.id}" for t in self._triggers.all() if t.agent == ref.id] + [
                    f"workflow:{w.id}"
                    for w in (self._workflows.all() if self._workflows else [])
                    if any(s.agent == ref.id for s in w.walk())
                ]
            case StoreKind.WORKFLOW:
                return [f"trigger:{t.id}" for t in self._triggers.all() if t.workflow == ref.id] + [
                    f"workflow:{w.id}"
                    for w in (self._workflows.all() if self._workflows else [])
                    if w.id != ref.id and any(s.workflow == ref.id for s in w.walk())
                ]
            case _:
                return []

    async def uninstall(self, ref: StoreRef) -> StoreUninstallResult:
        """Removes one installed item and its record, in one commit; for a code
        connector also its folder. What it brought along, its Variables and its
        sign-ins stay: other items may use them."""
        if ref.kind is StoreKind.TRIGGER:
            raise StoreError("a trigger is deleted on the Triggers page")
        if not self._has(ref.kind, ref.id):
            raise StoreError(f"{ref.kind.value} {ref.id} is not installed")
        if ref.kind is StoreKind.AGENT and self._agents.is_fixed(ref.id):
            raise StoreError(f"{ref.id} is part of ai-os and cannot be removed")
        result = StoreUninstallResult(still_used_by=self.used_by(ref))
        async with self._store.batch(f"Store: uninstall {ref.kind.value} {ref.id}"):
            code = None
            try:
                match ref.kind:
                    case StoreKind.AGENT:
                        await self._agents.delete(ref.id)
                    case StoreKind.SKILL:
                        await self._skills.delete(ref.id)
                    case StoreKind.CONNECTOR:
                        connector = self._connectors.get(ref.id)
                        code = connector.config.get(CODE_KEY) if connector else None
                        await self._connectors.delete(ref.id)
                    case StoreKind.WORKFLOW:
                        await self._workflow_store().delete(ref.id)
            except CatalogError as exc:
                raise StoreError(str(exc)) from exc
            result.removed.append(str(ref))
            if isinstance(code, str) and not self._code_in_use(code):
                folder = f"code/{code}"
                result.removed += await self._store.remove_folder(folder, "")
            await self._installs.forget([ref])
        return result

    def _code_in_use(self, name: str) -> bool:
        """Whether another connector still runs this code."""
        return any(c.config.get(CODE_KEY) == name for c in self._connectors.all())

    def _prepare(self, item: StoreItem, user: User) -> Any:
        """The entity `item` becomes, checked as its save would check it, without
        writing anything: so an install that would fail does before its first write."""
        try:
            match item.kind:
                case StoreKind.AGENT:
                    agent = Agent.model_validate(item.document)
                    if "permissions" not in item.document:
                        # Written before permissions: as they were read then.
                        names = sorted(self._collections.defaults()) if self._collections else []
                        agent = DataGrants.convert(agent, names)
                    # A template may tighten, never loosen: "no approval" and
                    # writing data are this installation's to give. ai-os's own
                    # agents are not a template: `memory` writes the users.
                    if item.source != BuiltinSource.URL:
                        tight = {
                            k: v
                            for k, v in agent.permissions.items()
                            if not (
                                v is ToolApproval.ALLOW
                                or v is DataAccess.ASK
                                or v is DataAccess.WRITE
                            )
                        }
                        agent = agent.model_copy(update={"permissions": tight})
                    existing = self._agents.get(agent.id)
                    if existing is not None:
                        kept = {k: getattr(existing, k) for k in KEPT_AGENT}
                        agent = agent.model_copy(update=kept)
                    self._agents.check(agent)
                    return agent
                case StoreKind.SKILL:
                    skill = Skill.model_validate(item.document)
                    self._skills.check(skill)
                    return skill
                case StoreKind.CONNECTOR:
                    return Connector.model_validate(item.document)
                case StoreKind.TRIGGER:
                    trigger = {
                        **item.document,
                        "id": item.id,
                        "user_id": user.id,
                        "created_at": self._clock.now(),
                    }
                    return Trigger.model_validate(trigger)
                case StoreKind.WORKFLOW:
                    workflow = Workflow.model_validate(item.document)
                    existing = self._workflow_store().get(workflow.id)
                    if existing is not None:
                        kept = {k: getattr(existing, k) for k in KEPT_WORKFLOW}
                        workflow = workflow.model_copy(update=kept)
                    return workflow
        except (CatalogError, ValueError) as exc:
            raise StoreError(f"{item.kind.value} {item.copy_of or item.id}: {exc}") from exc
        raise StoreError(f"{item.kind.value} {item.id}: not something the Store installs")

    async def _put(self, item: StoreItem, user: User, entity: Any | None = None) -> list[str]:
        entity = entity if entity is not None else self._prepare(item, user)
        try:
            match item.kind:
                case StoreKind.AGENT:
                    await self._agents.save(entity)
                case StoreKind.SKILL:
                    await self._skills.save(entity)
                case StoreKind.CONNECTOR:
                    return await self._put_connector(entity, user, self._settings_of(item))
                case StoreKind.TRIGGER:
                    await self._triggers.put(entity)
                case StoreKind.WORKFLOW:
                    await self._workflow_store().put(entity)
        except (CatalogError, ValueError) as exc:
            raise StoreError(f"{item.kind.value} {item.copy_of or item.id}: {exc}") from exc
        return []

    async def _put_connector(
        self, connector: Connector, user: User, known: set[str] | None = None
    ) -> list[str]:
        existing = self._connectors.get(connector.id)
        if existing is not None:
            kept = {k: getattr(existing, k) for k in KEPT_CONNECTOR}
            config = self._kept_config(existing.config, connector.config, known)
            connector = connector.model_copy(update={**kept, "config": config})
        moved: list[str] = []
        if self._secrets is not None:
            config, moved = await self._secrets.extract(connector.id, connector.config, user.name)
            connector = connector.model_copy(update={"config": config})
        await self._connectors.put(connector)
        return moved

    @staticmethod
    def _kept_config(
        old: dict[str, Any], new: dict[str, Any], known: set[str] | None
    ) -> dict[str, Any]:
        """The template's config, with what the installation set on the code
        connector it replaces: its settings (those the new version still has, when
        its manifest says which) and its variable names. Another code, or none:
        the template's as it is."""
        code = new.get(CODE_KEY)
        if not code or old.get(CODE_KEY) != code:
            return new
        config = dict(new)
        settings = {
            k: v for k, v in (old.get(SETTINGS_KEY) or {}).items() if known is None or k in known
        }
        if settings or new.get(SETTINGS_KEY):
            config[SETTINGS_KEY] = {**(new.get(SETTINGS_KEY) or {}), **settings}
        names = {**(new.get(VARIABLES_KEY) or {}), **(old.get(VARIABLES_KEY) or {})}
        if names:
            config[VARIABLES_KEY] = names
        return config

    @staticmethod
    def _settings_of(item: StoreItem) -> set[str] | None:
        """The settings the item's code connector declares; None when it brings no
        code to read them from."""
        if item.code_folder is None:
            return None
        manifest = CodeConnectorLibrary.load(item.code_folder / MANIFEST)
        properties = (manifest.settings.get("properties") or {}) if manifest else None
        return set(properties) if properties is not None else None

    async def _save_variables(self, plan: StorePlan, values: dict[str, str], user: User) -> None:
        fields = {f.variable: f for f in plan.variables}
        typed = {k: v.strip() for k, v in values.items() if v.strip()}
        unknown = sorted(set(typed) - set(fields))
        if unknown:
            raise StoreError(f"{plan.item.id} asks for no {', '.join(unknown)}")
        for name, value in typed.items():
            field = fields[name]
            try:
                await self._variables.save(
                    name, value, field.secret, False, f"{plan.item.id}: {field.label}", user.name
                )
            except CatalogError as exc:
                raise StoreError(str(exc)) from exc

    def _has(self, kind: StoreKind, item_id: str) -> bool:
        match kind:
            case StoreKind.AGENT:
                return self._agents.get(item_id) is not None
            case StoreKind.SKILL:
                return self._skills.get(item_id) is not None
            case StoreKind.CONNECTOR:
                return self._connectors.get(item_id) is not None
            case StoreKind.TRIGGER:
                return self._triggers.get(item_id) is not None  # by the id it got here
            case StoreKind.WORKFLOW:
                return self._workflows is not None and self._workflows.get(item_id) is not None

    def _workflow_store(self) -> Collection[Workflow]:
        if self._workflows is None:
            raise StoreError("workflows are not available here")
        return self._workflows

    @staticmethod
    def _code_files(item: StoreItem) -> dict[str, str]:
        """The code connector's files as text; anything else refuses the install."""
        assert item.code_folder is not None
        files = {}
        for file in sorted(item.code_folder.rglob("*")):
            relative = file.relative_to(item.code_folder)
            if not file.is_file() or SKIPPED & set(relative.parts) or file.suffix == ".pyc":
                continue
            if file.is_symlink() or file.stat().st_size > MAX_CODE_FILE:
                raise StoreError(f"code/{item.code_name}/{relative}: not a plain file under 1 MiB")
            try:
                files[relative.as_posix()] = file.read_text("utf-8")
            except UnicodeDecodeError as exc:
                raise StoreError(f"code/{item.code_name}/{relative}: not a text file") from exc
        return files
