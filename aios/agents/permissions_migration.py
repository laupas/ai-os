import logging
from collections.abc import Callable
from typing import Any

import yaml

from aios.agents.data_grants import ALL_DATA, DataGrants
from aios.bootstrap.startup_step import StartupStep
from aios.config.app_config import AppConfig
from aios.config.config_yaml_editor import ConfigYamlEditor
from aios.config_repo.git_document_store import GitDocumentStore
from aios.entities.agents.agent import Agent
from aios.entities.agents.permission_values import PermissionValues
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.configurable_collections import ConfigurableCollections
from aios.web.aios_yaml_file import AiosYamlFile

log = logging.getLogger(__name__)

MIGRATIONS = ".aios-migrations.yaml"
AGENTS = "permissions"
EXPLICIT = "permissions-explicit"
OLDER_APPROVAL = ("tools", "always", "deny")
NEW_INSTALLATION = {
    "memories": AgentAccess.WRITE,
    "conversations": AgentAccess.READ,
    "approvals": AgentAccess.READ,
    "triggers": AgentAccess.READ,
    "users": AgentAccess.READ,
}
"""What a new installation gives every agent: little. The seed agents that write
(`memory` the users, `triggers` and the configurator the triggers) say so
themselves; groups and teams are no agent's."""


class PermissionsMigration(StartupStep):
    """`permissions` replace the tool settings under `approval`, `collection_access`
    and the data tools granted one by one (until 2026-12-08):

    - in aios.yaml, whenever it still has the older sections (they are read under
      the new name already, so this only tidies the file);
    - once per configuration repository (`permissions`), every agent through
      `DataGrants`, so each reaches no more data than before, and `approvals` is
      written as `permissions`;
    - once per configuration repository (`permissions-explicit`), since a
      collection aios.yaml does not name is `none`: each collection's former
      built-in access written into aios.yaml where it named none (on a new
      installation `NEW_INSTALLATION` instead), and the briefly written `data:*`
      (globally and in agents) as one setting per collection.

    The marks are in the repository, like `AccessListsMigration`'s.
    """

    def __init__(
        self,
        store: GitDocumentStore,
        agents: Collection[Agent],
        config: AiosYamlFile,
        collections: ConfigurableCollections,
        new_installation: Callable[[], bool] = lambda: False,
    ) -> None:
        self._new_installation = new_installation
        self._store = store
        self._agents = agents
        self._config = config
        self._collections = collections

    async def run(self) -> None:
        await self._tidy_aios_yaml()
        if AGENTS not in self._done():
            await self._agents_once(
                AGENTS, "Permissions: agents keep the data access they had", DataGrants.convert
            )
        if EXPLICIT not in self._done():
            await self._explicit_aios_yaml()
            await self._agents_once(
                EXPLICIT, "Permissions: one setting per collection", DataGrants.expand
            )

    async def _agents_once(self, mark: str, message: str, change: Any) -> None:
        names = sorted(self._collections.defaults())
        changed = 0
        async with self._store.batch(message):
            for agent in self._agents.all():
                after = change(agent, names)
                if after != agent or mark == AGENTS:  # the first also renames `approvals`
                    await self._agents.put(after)
                    changed += 1
            text = yaml.safe_dump(sorted([*self._done(), mark]), allow_unicode=True)
            await self._store.write_file(MIGRATIONS, text, "")
        log.info("%s: %d agents changed", mark, changed)

    async def _explicit_aios_yaml(self) -> None:
        text = self._config.read()
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            return
        if not isinstance(data, dict):
            return
        current = {k: v.value for k, v in AppConfig.model_validate(data).permissions.items()}
        everything = current.pop(ALL_DATA, None)
        wanted = dict(current)
        defaults = self._collections.defaults()
        if self._new_installation():
            defaults = {n: NEW_INSTALLATION.get(n, AgentAccess.NONE) for n in defaults}
        for name, access in sorted(defaults.items()):
            key = PermissionValues.data_key(name)
            value = everything or access.value
            if key not in wanted and value != AgentAccess.NONE.value:
                wanted[key] = value
        if wanted == current and everything is None:
            return
        editor = ConfigYamlEditor()
        changed = editor.replace_section(text, "permissions", None)
        changed = editor.replace_section(changed, "permissions", wanted or None)
        await self._config.write(changed, "aios.yaml: every collection agents reach, by name")
        log.info("aios.yaml: collections' access written out")

    async def _tidy_aios_yaml(self) -> None:
        text = self._config.read()
        try:
            data = yaml.safe_load(text) or {}
        except yaml.YAMLError:
            return  # ai-os would not have started; nothing to do here
        if not isinstance(data, dict):
            return
        approval = data.get("approval")
        older = isinstance(approval, dict) and any(k in approval for k in OLDER_APPROVAL)
        if not older and "collection_access" not in data:
            return
        permissions = {k: v.value for k, v in AppConfig.model_validate(data).permissions.items()}
        editor = ConfigYamlEditor()
        changed = editor.replace_section(text, "collection_access", None)
        if isinstance(approval, dict):
            rest: dict[str, Any] = {k: v for k, v in approval.items() if k not in OLDER_APPROVAL}
            changed = editor.replace_section(changed, "approval", None)
            if rest:
                changed = editor.replace_section(changed, "approval", rest)
        changed = editor.replace_section(changed, "permissions", None)
        changed = editor.replace_section(changed, "permissions", permissions or None)
        await self._config.write(
            changed, "aios.yaml: approvals and collection access are permissions"
        )
        log.info("aios.yaml: approval tools and collection_access moved to permissions")

    def _done(self) -> list[str]:
        try:
            data = yaml.safe_load(self._store.read_file(MIGRATIONS) or "") or []
        except yaml.YAMLError:
            return []
        return [str(d) for d in data] if isinstance(data, list) else []
