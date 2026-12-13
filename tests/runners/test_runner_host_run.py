import json
from dataclasses import replace as dataclasses_replace
from pathlib import Path

from aios_runner.credential_opener import CredentialOpener
from claude_agent_sdk import ClaudeAgentOptions

from aios.approvals.host_scope import HostScope
from aios.engine.session_files import SessionFiles
from aios.entities.runners.host_access import HostAccess
from aios.entities.runners.runner import Runner
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.remote_cli_transport import RemoteCliTransport
from aios.runners.runner_host_run import RunnerHostRun
from aios.runners.skill_bundle import SkillBundle
from tests.runners.fake_link import FakeLink


def _run(tmp_path: Path, access: HostAccess, public_key: str) -> tuple[RunnerHostRun, FakeLink]:
    skills = tmp_path / "skills"
    (skills / "notes" / "scripts").mkdir(parents=True, exist_ok=True)
    (skills / "notes" / "SKILL.md").write_text("---\nname: notes\n---\nTake notes.")
    (skills / "notes" / "scripts" / "x.py").write_text("print(1)")
    fake = FakeLink()
    scope = HostScope(runner="mac", access=access, workdir="/tmp/w/k", shell=True)
    run = RunnerHostRun(
        Runner(id="mac", public_key=public_key),
        fake.link,
        scope,
        "k",
        CredentialSealer(),
        SkillBundle(skills),
        "0.2.187",
    )
    return run, fake


def _options() -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        system_prompt="You help.",
        mcp_servers={
            "aios": {"type": "sdk", "name": "aios", "instance": object()},  # type: ignore[typeddict-item]
            "gmail": {"type": "stdio", "command": "npx", "env": {"TOKEN": "secret"}},
        },
        env={"CLAUDE_CODE_OAUTH_TOKEN": "sk-oauth", "ANTHROPIC_API_KEY": "", "X": "1"},
        skills=["notes"],
        setting_sources=["project"],
        max_buffer_size=1024,
    )


async def test_only_ai_os_own_tools_go_along_and_the_credentials_go_sealed(tmp_path) -> None:
    private, public = CredentialOpener.new_key()
    run, fake = _run(tmp_path, HostAccess.FILES, public)

    options = run.adapt(_options())
    transport = run.transport(options)
    assert isinstance(transport, RemoteCliTransport)
    await transport.connect()

    [start] = fake.sent
    assert start["type"] == "start" and start["key"] == "k" and start["access"] == "files"
    assert "gmail" not in json.dumps(start["args"]) and "secret" not in json.dumps(start)
    assert "sk-oauth" not in json.dumps(start)
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in start["env"] and start["env"]["X"] == "1"
    assert CredentialOpener(private).open(start["sealed"]) == {
        "CLAUDE_CODE_OAUTH_TOKEN": "sk-oauth"
    }
    assert set(start["skills"]) == {"notes/SKILL.md", "notes/scripts/x.py"}
    settings = json.loads(start["args"][start["args"].index("--settings") + 1])
    assert settings["sandbox"]["enabled"] is True
    assert settings["sandbox"]["allowUnsandboxedCommands"] is False
    assert "Read(~/.ssh/**)" in settings["permissions"]["deny"]


async def test_the_sandbox_keeps_out_of_the_home_folder_and_full_has_no_limits(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    sandboxed, _ = _run(tmp_path, HostAccess.SANDBOX, public)
    options = sandboxed.adapt(_options())
    assert json.loads(options.settings or "{}")["permissions"]["deny"] == [
        "Read(~/**)",
        "Edit(~/**)",
    ]

    full, _ = _run(tmp_path, HostAccess.FULL, public)
    options = full.adapt(_options())
    assert options.sandbox is None and options.settings is None
    assert list(options.mcp_servers) == ["aios"]  # type: ignore[arg-type]


async def test_the_transport_carries_the_stream_both_ways(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    run, fake = _run(tmp_path, HostAccess.SANDBOX, public)
    transport = run.transport(run.adapt(_options()))
    await transport.connect()
    run_id = fake.sent[0]["run"]

    await transport.write('{"type":"user"}\n')
    await transport.end_input()
    fake.link.receive({"type": "stdout", "run": run_id, "line": "[SandboxDebug] x\n"})
    fake.link.receive({"type": "stdout", "run": run_id, "line": '{"type":"result"}\n'})
    fake.link.receive({"type": "exit", "run": run_id, "code": 0})
    messages = [m async for m in transport.read_messages()]
    await transport.close()

    assert [m["type"] for m in fake.sent] == ["start", "stdin", "end_input"]
    assert messages == [{"type": "result"}]
    assert fake.link.active == 0


async def test_a_lost_runner_ends_the_run_with_an_error(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    run, fake = _run(tmp_path, HostAccess.SANDBOX, public)
    transport = run.transport(run.adapt(_options()))
    await transport.connect()
    fake.link.drop()
    try:
        _ = [m async for m in transport.read_messages()]
    except Exception as exc:
        assert "exit code -1" in str(exc)
    else:
        raise AssertionError("expected an error")


async def test_the_agent_is_told_it_runs_on_the_runner(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    run, _ = _run(tmp_path, HostAccess.SANDBOX, public)
    prompt = str(run.adapt(_options()).system_prompt)
    assert prompt.startswith("You help.")
    assert "You run on the computer `mac` (Darwin arm64)" in prompt
    assert "`/tmp/w/k`" in prompt and "sandbox" in prompt


SID = "0b1c2d3e-0000-4000-8000-000000000001"


def _carrying(
    tmp_path: Path, public_key: str, answer
) -> tuple[RunnerHostRun, FakeLink, SessionFiles]:  # type: ignore[no-untyped-def]
    sessions = SessionFiles(tmp_path / "claude", tmp_path / "app")
    fake = FakeLink(features=["sessions"], answer=answer)
    scope = HostScope(runner="mac", access=HostAccess.SANDBOX, workdir="/tmp/w/k")
    run = RunnerHostRun(
        Runner(id="mac", public_key=public_key),
        fake.link,
        scope,
        "k",
        CredentialSealer(),
        SkillBundle(tmp_path / "skills"),
        "0.2.187",
        sessions=sessions,
    )
    return run, fake, sessions


async def test_the_session_goes_along_and_comes_back(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    later = {f"{SID}.jsonl": "dHdvCg=="}  # "two"
    run, fake, sessions = _carrying(tmp_path, public, lambda m: {"files": later})
    sessions.write(SID, {f"{SID}.jsonl": "b25lCg=="})  # "one"
    options = run.adapt(dataclasses_replace(_options(), resume=SID))
    await run.transport(options).connect()
    [start] = fake.sent
    assert start["session"] == {"id": SID, "files": {f"{SID}.jsonl": "b25lCg=="}}

    await run.keep_session(SID)
    assert fake.sent[-1]["type"] == "session" and fake.sent[-1]["key"] == "k"
    assert sessions.read(SID) == later


async def test_a_session_that_cannot_come_back_is_dropped_here(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    run, fake, sessions = _carrying(tmp_path, public, lambda m: {"error": "gone"})
    sessions.write(SID, {f"{SID}.jsonl": "b25lCg=="})
    await run.keep_session(SID)
    assert sessions.read(SID) is None  # behind the runner's: not to be resumed

    options = run.adapt(dataclasses_replace(_options(), resume=SID))
    await run.transport(options).connect()
    assert fake.sent[-1]["session"] == {"id": SID, "files": None}  # the runner drops its own


async def test_a_runner_without_sessions_gets_none_and_is_not_asked(tmp_path) -> None:
    _, public = CredentialOpener.new_key()
    run, fake = _run(tmp_path, HostAccess.SANDBOX, public)
    options = run.adapt(dataclasses_replace(_options(), resume=SID))
    await run.transport(options).connect()
    await run.keep_session(SID)
    assert [m["type"] for m in fake.sent] == ["start"] and "session" not in fake.sent[0]
