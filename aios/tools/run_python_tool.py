import asyncio
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from aios.config.python_config import PythonConfig
from aios.sandbox.python_run import PythonRun
from aios.sandbox.python_sandbox import PythonSandbox
from aios.tools.aios_tool import AiosTool
from aios.tools.connector_input import ConnectorInput
from aios.tools.connector_input_source import ConnectorInputSource
from aios.tools.script_outputs import ScriptOutputs
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_SCRIPT = 200_000
MAX_INPUTS = 20
SHOWN_STDOUT = 20_000
SHOWN_STDERR = 6_000


class RunPythonTool(AiosTool):
    """Runs a Python script the agent wrote in ai-os's sandbox (`PythonSandbox`),
    on connector data ai-os fetches for it first (`ConnectorInputSource`), and
    hands the files it writes to the user (`ScriptOutputs`). For work a model
    should not do by hand: adding up many rows, building a large or formatted
    workbook. The data never passes through the model; only what the script prints
    comes back."""

    NAME = "run_python"

    def __init__(
        self,
        sandbox: PythonSandbox,
        fetcher: ConnectorInputSource,
        outputs: ScriptOutputs,
        config: Callable[[], PythonConfig],
    ) -> None:
        self._sandbox = sandbox
        self._fetcher = fetcher
        self._outputs = outputs
        self._config = config

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        limits = self._config()
        return (
            "Run a Python script in a sandbox, for exact work on data: sums over many "
            "rows, time calculations, or an Excel workbook with formatting (fills, "
            "comments, merged cells). Python 3 with its standard library and openpyxl; "
            "no other packages (no pandas), no network, no access to ai-os. "
            "`inputs` are connector tool calls ai-os makes before the script runs, as if "
            "you made them: each lands in /in/<name>.json as a JSON list of results, one "
            "per page; give `pages` for a tool that pages (the argument for the next "
            "page and the result field naming it) and every page is fetched. Read data "
            "only from /in, never paste it into the script. Write files for the user to "
            "/out: .xlsx becomes a download, .md a document; /tmp is scratch space. "
            "Print a short summary (counts, totals, problems found): that is all you see "
            f"of the run. Limits: {limits.seconds} s, {limits.memory_mb} MB memory, "
            f"{limits.disk_mb} MB written, {limits.input_mb} MB of inputs."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "script": {"type": "string", "description": "The Python script"},
                "inputs": {
                    "type": "array",
                    "description": "Connector data to fetch first, each to /in/<name>.json",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "File name, no extension"},
                            "connector": {"type": "string"},
                            "tool": {"type": "string", "description": "The tool's own name"},
                            "arguments": {"type": "object"},
                            "pages": {
                                "type": "object",
                                "properties": {
                                    "argument": {
                                        "type": "string",
                                        "description": "Argument taking the next page (offset)",
                                    },
                                    "next": {
                                        "type": "string",
                                        "description": "Result field naming it (next_offset)",
                                    },
                                    "max": {"type": "integer", "description": "At most (100)"},
                                },
                            },
                        },
                        "required": ["name", "connector", "tool"],
                    },
                },
            },
            "required": ["script"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        if not self._sandbox.available:
            raise ToolError("Python is not installed in this ai-os, so scripts cannot run.")
        script = str(args.get("script") or "")
        if not script.strip() or len(script) > MAX_SCRIPT:
            raise ToolError(f"The script must have 1 to {MAX_SCRIPT:,} characters.")
        inputs = self._inputs(args.get("inputs"))
        limits = self._config()
        files, fetched = await self._fetcher.fetch(inputs, context, limits.input_mb * 1024**2)
        result = await asyncio.to_thread(self._sandbox.run, script, files)
        handed = await self._outputs.publish(result.files, context) if result.files else []
        return self._report(result, fetched, handed, limits)

    @staticmethod
    def _inputs(raw: Any) -> list[ConnectorInput]:
        if raw in (None, []):
            return []
        if not isinstance(raw, list) or len(raw) > MAX_INPUTS:
            raise ToolError(f"inputs is a list of at most {MAX_INPUTS} connector calls.")
        try:
            inputs = [ConnectorInput.model_validate(i) for i in raw]
        except ValidationError as exc:
            error = exc.errors()[0]
            where = ".".join(str(p) for p in error["loc"])
            raise ToolError(f"An input is not right ({where}): {error['msg']}.") from exc
        names = [i.name for i in inputs]
        if len(set(names)) != len(names):
            raise ToolError("Every input needs a name of its own.")
        return inputs

    @staticmethod
    def _report(
        result: PythonRun, fetched: list[str], handed: list[str], limits: PythonConfig
    ) -> str:
        if result.stopped == "time":
            state = f"Stopped after {limits.seconds} s."
        elif result.stopped == "disk":
            state = f"Stopped: it wrote more than {limits.disk_mb} MB; no files were kept."
        elif result.exit_code is None:
            state = "The script crashed."
        else:
            state = f"Exit code {result.exit_code}."
        parts = [state]
        if fetched:
            parts.append("Inputs:\n" + "\n".join(fetched))
        if result.stdout:
            parts.append("Output:\n" + RunPythonTool._tail(result.stdout, SHOWN_STDOUT))
        if result.stderr:
            parts.append("Errors:\n" + RunPythonTool._tail(result.stderr, SHOWN_STDERR))
        if handed:
            parts.append("Files:\n" + "\n".join(handed))
        return "\n\n".join(parts)

    @staticmethod
    def _tail(text: str, room: int) -> str:
        return text if len(text) <= room else "[…]\n" + text[-room:]
