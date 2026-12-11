from typing import Any

import yaml

from aios.config.config_yaml_editor import ConfigYamlEditor
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_part import RenamePart
from aios.web.aios_yaml_file import AiosYamlFile


class PermissionReferences(RenamePart):
    """`permissions` in aios.yaml name a connector's tools as
    `mcp__<connector>__<tool>` (or `mcp__<connector>__*`)."""

    def __init__(self, config: AiosYamlFile, editor: ConfigYamlEditor) -> None:
        self._config = config
        self._editor = editor

    def _permissions(self) -> dict[str, Any]:
        try:
            loaded = yaml.safe_load(self._config.read()) or {}
        except yaml.YAMLError:
            return {}
        value = loaded.get("permissions") if isinstance(loaded, dict) else None
        return value if isinstance(value, dict) else {}

    def uses(self, kind: RenameKind, old: str) -> list[str]:
        if kind is not RenameKind.CONNECTOR:
            return []
        prefix = f"mcp__{old}__"
        count = sum(1 for k in self._permissions() if str(k).startswith(prefix))
        return [f"{count} permission{'s' if count > 1 else ''} in aios.yaml"] if count else []

    async def apply(self, kind: RenameKind, old: str, new: str) -> None:
        if not self.uses(kind, old):
            return
        prefix = f"mcp__{old}__"
        renamed = {
            (f"mcp__{new}__{k[len(prefix) :]}" if str(k).startswith(prefix) else k): v
            for k, v in self._permissions().items()
        }
        text = self._editor.replace_section(self._config.read(), "permissions", renamed)
        await self._config.write(text, "")
