import json
import logging
import os
from pathlib import Path
from typing import Any

from aios.common.clock import Clock
from aios.connectors.connector_status import ConnectorStatus

log = logging.getLogger(__name__)


class ConnectorStatusBoard:
    """Each connector's state and tools, from the `init` message of the latest turn.

    An external server's tools are only known once it has been started, so this is
    also how the console can offer them one by one. The state is kept in memory and
    fills again with the first turn after a restart; the tool names are also kept in
    `tools_file` (names only, nothing secret), so the console can still offer them
    then. A probe also brings each tool's description, kept the same way beside it
    (`<tools_file stem>-descriptions.json`), shortened to its first paragraph.
    """

    DESCRIPTION_CHARS = 300

    def __init__(self, clock: Clock, tools_file: Path | None = None) -> None:
        self._clock = clock
        self._statuses: dict[str, ConnectorStatus] = {}
        self._tools_file = Path(tools_file) if tools_file else None
        self._remembered = self._load()
        self._descriptions = self._load_descriptions()

    def record(self, init: dict[str, Any]) -> None:
        tools: dict[str, list[str]] = {}
        for name in init.get("tools") or []:
            if isinstance(name, str) and name.startswith("mcp__"):
                server, _, tool = name[5:].partition("__")
                tools.setdefault(server, []).append(tool)
        now = self._clock.now()
        for server in init.get("mcp_servers") or []:
            name = server.get("name") if isinstance(server, dict) else None
            if name:
                self._statuses[name] = ConnectorStatus(
                    name=name,
                    status=server.get("status"),
                    tools=sorted(tools.get(name, [])),
                    seen_at=now,
                )
        self._remember({name: sorted(found) for name, found in tools.items()})

    def set(
        self,
        name: str,
        status: str,
        tools: list[str],
        error: str | None = None,
        descriptions: dict[str, str] | None = None,
    ) -> None:
        """What a probe of one connector found."""
        self._statuses[name] = ConnectorStatus(
            name=name, status=status, tools=sorted(tools), error=error, seen_at=self._clock.now()
        )
        if tools:
            self._remember({name: sorted(tools)})
        if descriptions:
            self._remember_descriptions(name, descriptions)

    def get(self, name: str) -> ConnectorStatus | None:
        return self._statuses.get(name)

    def tools_of(self, name: str) -> list[str] | None:
        """Seen since the start, else as last seen before it; None when never seen."""
        status = self._statuses.get(name)
        if status and status.tools:
            return status.tools
        return self._remembered.get(name) or None

    def descriptions_of(self, name: str) -> dict[str, str]:
        """What the connector's tools say they do, as its last probe found; may be empty."""
        return dict(self._descriptions.get(name, {}))

    @classmethod
    def _short(cls, text: str) -> str:
        first = text.strip().split("\n\n")[0].strip()
        if len(first) <= cls.DESCRIPTION_CHARS:
            return first
        return first[: cls.DESCRIPTION_CHARS - 1].rstrip() + "…"

    def _descriptions_file(self) -> Path | None:
        if self._tools_file is None:
            return None
        return self._tools_file.with_name(f"{self._tools_file.stem}-descriptions.json")

    def _load_descriptions(self) -> dict[str, dict[str, str]]:
        file = self._descriptions_file()
        if file is None or not file.exists():
            return {}
        try:
            data = json.loads(file.read_text("utf-8"))
            return {
                str(k): {str(t): str(d) for t, d in v.items()}
                for k, v in data.items()
                if isinstance(v, dict)
            }
        except (OSError, ValueError, AttributeError):
            log.warning("could not read %s; tool descriptions are learnt again", file)
            return {}

    def _remember_descriptions(self, name: str, descriptions: dict[str, str]) -> None:
        short = {t: self._short(d) for t, d in sorted(descriptions.items()) if d and d.strip()}
        if not short or self._descriptions.get(name) == short:
            return
        self._descriptions[name] = short
        file = self._descriptions_file()
        if file is None:
            return
        self._write(file, self._descriptions)

    def _load(self) -> dict[str, list[str]]:
        if self._tools_file is None or not self._tools_file.exists():
            return {}
        try:
            data = json.loads(self._tools_file.read_text("utf-8"))
            return {str(k): [str(t) for t in v] for k, v in data.items() if isinstance(v, list)}
        except (OSError, ValueError, AttributeError):
            log.warning("could not read %s; connector tools are learnt again", self._tools_file)
            return {}

    def _remember(self, tools: dict[str, list[str]]) -> None:
        changed = {k: v for k, v in tools.items() if v and self._remembered.get(k) != v}
        if not changed:
            return
        self._remembered.update(changed)
        if self._tools_file is None:
            return
        self._write(self._tools_file, self._remembered)

    @staticmethod
    def _write(file: Path, data: dict[str, Any]) -> None:
        try:
            file.parent.mkdir(parents=True, exist_ok=True)
            partial = file.with_suffix(".tmp")
            partial.write_text(json.dumps(data, indent=2, sort_keys=True), "utf-8")
            os.replace(partial, file)
        except OSError:
            log.warning("could not write %s", file, exc_info=True)
