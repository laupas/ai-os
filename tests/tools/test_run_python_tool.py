import io
import json
from contextlib import asynccontextmanager
from typing import Any

import pytest
from mcp import types
from openpyxl import Workbook, load_workbook

from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.config.python_config import PythonConfig
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.users.user import User
from aios.sandbox.python_run import PythonRun
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.connector_input import ConnectorInput
from aios.tools.connector_input_fetcher import ConnectorInputFetcher
from aios.tools.connector_input_slot import ConnectorInputSlot
from aios.tools.run_python_tool import RunPythonTool
from aios.tools.script_outputs import ScriptOutputs
from aios.tools.script_workbook import ScriptWorkbook
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from tests.conversations.test_artifacts import FAKE, _conversation_id, _setup

ALICE = User(id="alice", name="Alice")


def _context(agent: str | None = "payroll") -> ToolContext:
    return ToolContext(conversation_id="c", user=ALICE, binding=FAKE, agent=agent)


class _Sandbox:
    def __init__(self, run: PythonRun, available: bool = True) -> None:
        self.result, self.available, self.calls = run, available, []

    def run(self, script: str, inputs: dict[str, bytes]) -> PythonRun:
        self.calls.append((script, inputs))
        return self.result


class _Inputs:
    def __init__(self) -> None:
        self.asked: list[ConnectorInput] = []

    async def fetch(self, inputs, context, max_bytes):  # type: ignore[no-untyped-def]
        self.asked = inputs
        return {f"{i.name}.json": b"[]" for i in inputs}, [f"/in/{i.name}.json" for i in inputs]


class _Outputs:
    async def publish(self, files, context):  # type: ignore[no-untyped-def]
        return [f"{name}: published" for name in files]


def _tool(run: PythonRun, inputs: Any = None, available: bool = True) -> RunPythonTool:
    return RunPythonTool(
        _Sandbox(run, available),  # type: ignore[arg-type]
        inputs or _Inputs(),
        _Outputs(),  # type: ignore[arg-type]
        lambda: PythonConfig(seconds=60),
    )


async def test_the_tool_fetches_runs_and_reports() -> None:
    inputs = _Inputs()
    tool = _tool(PythonRun(exit_code=0, stdout="58 rows", files={"r.xlsx": b"x"}), inputs)
    result = await tool.run(
        {
            "script": "print(1)",
            "inputs": [
                {
                    "name": "checkins",
                    "connector": "maconomy",
                    "tool": "find",
                    "arguments": {"month": 12},
                    "pages": {"argument": "offset", "next": "next_offset"},
                }
            ],
        },
        _context(),
    )
    assert "Exit code 0." in result and "58 rows" in result
    assert "/in/checkins.json" in result and "r.xlsx: published" in result
    assert inputs.asked[0].pages is not None and inputs.asked[0].arguments == {"month": 12}


async def test_stops_and_crashes_are_reported_not_raised() -> None:
    late = await _tool(PythonRun(stopped="time")).run({"script": "x"}, _context())
    assert "Stopped after 60 s" in late
    crash = await _tool(PythonRun(exit_code=1, stderr="Traceback")).run({"script": "x"}, _context())
    assert "Exit code 1." in crash and "Traceback" in crash


@pytest.mark.parametrize(
    "args",
    [
        {"script": ""},
        {"script": "x", "inputs": "no list"},
        {"script": "x", "inputs": [{"name": "../etc", "connector": "c", "tool": "t"}]},
        {"script": "x", "inputs": [{"name": "a", "connector": "c", "tool": "t", "extra": 1}]},
        {
            "script": "x",
            "inputs": [
                {"name": "a", "connector": "c", "tool": "t"},
                {"name": "a", "connector": "c", "tool": "u"},
            ],
        },
    ],
)
async def test_wrong_arguments_are_refused(args: dict[str, Any]) -> None:
    with pytest.raises(ToolError):
        await _tool(PythonRun(exit_code=0)).run(args, _context())


async def test_without_the_runtime_the_tool_says_so() -> None:
    with pytest.raises(ToolError, match="not installed"):
        await _tool(PythonRun(), available=False).run({"script": "x"}, _context())


async def test_the_slot_refuses_inputs_until_connected() -> None:
    slot = ConnectorInputSlot()
    assert await slot.fetch([], _context(), 10) == ({}, [])
    with pytest.raises(ToolError, match="not ready"):
        await slot.fetch([ConnectorInput(name="a", connector="c", tool="t")], _context(), 10)


# The fetcher, with a fake connector.


class _Session:
    def __init__(self, pages: list[Any], error: bool = False) -> None:
        self.pages, self.error, self.calls = pages, error, []

    async def call_tool(self, tool: str, arguments: dict[str, Any]) -> types.CallToolResult:
        self.calls.append((tool, dict(arguments)))
        page = self.pages[len(self.calls) - 1]
        return types.CallToolResult(
            content=[types.TextContent(text=json.dumps(page))], is_error=self.error
        )


class _Opener:
    def __init__(self, session: _Session) -> None:
        self.session, self.configs = session, []

    @asynccontextmanager
    async def open(self, config):  # type: ignore[no-untyped-def]
        self.configs.append(config)
        yield self.session


class _Catalog:
    def __init__(self, available: bool = True) -> None:
        self.available = available

    def server_config(self, name: str, user: User | None = None) -> dict[str, Any] | None:
        return (
            {"url": f"https://{name}", "user": user.id if user else None}
            if self.available
            else None
        )


class _Policy:
    def __init__(self, decision: PolicyDecision) -> None:
        self.decision, self.calls = decision, []

    def evaluate(self, call):  # type: ignore[no-untyped-def]
        self.calls.append(call)
        return self.decision


class _Approvals:
    def __init__(self, answer: str | None) -> None:
        self.answer, self.asked = answer, []

    async def request(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        self.asked.append((args, kwargs))
        return self.answer


def _fetcher(session, decision=None, answer="Yes", available=True):  # type: ignore[no-untyped-def]
    policy = _Policy(decision or PolicyDecision.allow())
    approvals = _Approvals(answer)
    fetcher = ConnectorInputFetcher(
        _Catalog(available),  # type: ignore[arg-type]
        _Opener(session),  # type: ignore[arg-type]
        policy,
        approvals,  # type: ignore[arg-type]
    )
    return fetcher, policy, approvals


PAGED = ConnectorInput(
    name="checkins",
    connector="maconomy",
    tool="find",
    arguments={"month": 12},
    pages={"argument": "offset", "next": "next_offset"},  # type: ignore[arg-type]
)


async def test_every_page_is_fetched_as_the_agent_for_its_user() -> None:
    session = _Session([{"rows": [1], "next_offset": 200}, {"rows": [2], "next_offset": None}])
    fetcher, policy, _ = _fetcher(session)
    files, lines = await fetcher.fetch([PAGED], _context(), 10**6)
    assert json.loads(files["checkins.json"]) == [
        {"rows": [1], "next_offset": 200},
        {"rows": [2], "next_offset": None},
    ]
    assert session.calls == [("find", {"month": 12}), ("find", {"month": 12, "offset": 200})]
    [call] = policy.calls
    assert call.tool_name == "mcp__maconomy__find" and call.agent == "payroll"
    assert call.user.id == "alice" and "2 page(s)" in lines[0]


async def test_a_refusal_a_no_an_error_or_too_much_stops_the_run() -> None:
    denied, _, _ = _fetcher(_Session([{}]), PolicyDecision.deny("not granted"))
    with pytest.raises(ToolError, match="not granted"):
        await denied.fetch([PAGED], _context(), 10**6)
    ask = PolicyDecision(verdict=PolicyVerdict.ASK, question="Read Maconomy?")
    refused, _, approvals = _fetcher(_Session([{}]), ask, answer="No")
    with pytest.raises(ToolError, match="not approved"):
        await refused.fetch([PAGED], _context(), 10**6)
    assert "Read Maconomy?" in approvals.asked[0][0][2]
    allowed, _, _ = _fetcher(_Session([{"next_offset": None}]), ask, answer="Yes")
    assert "checkins.json" in (await allowed.fetch([PAGED], _context(), 10**6))[0]
    failing, _, _ = _fetcher(_Session([{"message": "boom"}], error=True))
    with pytest.raises(ToolError, match="error"):
        await failing.fetch([PAGED], _context(), 10**6)
    big, _, _ = _fetcher(_Session([{"rows": "x" * 1000, "next_offset": None}]))
    with pytest.raises(ToolError, match="more than"):
        await big.fetch([PAGED], _context(), 100)
    gone, _, _ = _fetcher(_Session([{}]), available=False)
    with pytest.raises(ToolError, match="not available"):
        await gone.fetch([PAGED], _context(), 10**6)
    nobody, _, _ = _fetcher(_Session([{}]))
    with pytest.raises(ToolError, match="named agent"):
        await nobody.fetch([PAGED], _context(agent=None), 10**6)


# What a script hands back.


async def test_outputs_become_artifacts_and_other_files_are_left_out() -> None:
    world, store, publisher = await _setup()
    cid = await _conversation_id(world)
    book = Workbook()
    book.active.append(["x", 1])
    data = io.BytesIO()
    book.save(data)
    outputs = ScriptOutputs(publisher, ScriptWorkbook(), AiContentMark())
    context = ToolContext(conversation_id=cid, user=world.alice, binding=FAKE)
    lines = await outputs.publish(
        {"December 2026.xlsx": data.getvalue(), "notes.md": b"# Notes", "x.sh": b"rm -rf /"},
        context,
    )
    assert any("aios:artifact/" in line for line in lines if line.startswith("December"))
    assert any("left out" in line for line in lines if line.startswith("x.sh"))
    messages = await world.recorder.history(cid)
    formats = {m.artifact.format for m in messages if m.artifact}
    assert formats == {ArtifactFormat.XLSX, ArtifactFormat.MARKDOWN}
    xlsx = next(
        m.artifact for m in messages if m.artifact and m.artifact.format is ArtifactFormat.XLSX
    )
    kept = await store.get(xlsx.id)
    assert (
        kept is not None
        and load_workbook(io.BytesIO(kept.data)).properties.title == "December 2026"
    )
