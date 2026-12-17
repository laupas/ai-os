import asyncio
import sys
from pathlib import Path

import aiohttp
from aiohttp import web
from aiohttp.test_utils import TestServer
from aios_runner.cli_process import CliProcess
from aios_runner.runner_client import RunnerClient
from aios_runner.runner_joiner import RunnerJoiner

from aios.entities.runners.runner import Runner
from aios.entities.tokens.api_token import ApiToken
from aios.runners.credential_sealer import CredentialSealer
from aios.runners.remote_cli_transport import RemoteCliTransport
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.tokens.api_tokens import ApiTokens
from aios.web.routes.runner_hook_routes import RunnerHookRoutes
from tests.fakes.fake_clock import FakeClock

FAKE_CLI = Path(__file__).with_name("fake_cli.py")


async def _wait_for(check, seconds: float = 5.0):  # type: ignore[no-untyped-def]
    for _ in range(int(seconds / 0.02)):
        if (value := check()) is not None:
            return value
        await asyncio.sleep(0.02)
    raise AssertionError("timed out")


async def test_a_computer_joins_connects_and_runs_a_cli(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("aios_runner.runner_config.HOME", tmp_path / "home")
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setattr(CliProcess, "cli", staticmethod(lambda: sys.executable))
    runners = Collection(
        CollectionDefinition(name="runners", entity=Runner), InMemoryDocumentStore()
    )
    await runners.put(Runner(id="mac", labels=["mac"]))
    registry = RunnerRegistry()
    clock = FakeClock()
    tokens = ApiTokens(
        Collection(
            CollectionDefinition(name="api-tokens", entity=ApiToken), InMemoryDocumentStore()
        ),
        clock,
    )
    join = RunnerJoin(runners, tokens, registry, clock)
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / "aios_runner-2.0.0-py3-none-any.whl").write_bytes(b"wheel")
    app = web.Application()
    RunnerHookRoutes(join, registry, tmp_path / "dist", None).register(app)
    server = TestServer(app)
    await server.start_server()
    url = str(server.make_url("")).rstrip("/")
    client_task: asyncio.Task[None] | None = None
    try:
        token = await join.invite(runners.get("mac"))  # type: ignore[arg-type]
        config = await RunnerJoiner.join(url, token)
        assert config.runner == "mac"

        client_task = asyncio.create_task(RunnerClient(config).run_forever())
        link = await _wait_for(lambda: registry.link("mac"))
        assert link.sandbox in {True, False} and link.work_root

        runner = runners.get("mac")
        assert runner is not None and runner.public_key
        transport = RemoteCliTransport(
            link,
            "run1",
            {
                "key": "conv-local",
                "args": [str(FAKE_CLI)],
                "env": {"PATH": "/usr/bin:/bin"},
                "sealed": CredentialSealer.seal(runner.public_key, {"TOKEN": "sealed-value"}),
                "access": "sandbox",
                "skills": {},
                "session": {"id": "s-1", "files": {"s-1.jsonl": "b25lCg=="}},
            },
            1024 * 1024,
        )
        await transport.connect()
        await transport.write("hello\n")
        await transport.end_input()
        messages = [m async for m in transport.read_messages()]
        await transport.close()

        assert messages[0]["type"] == "args" and messages[0]["token"] == "sealed-value"
        assert messages[1] == {
            "type": "echo",
            "line": "hello",
            "cwd": link.workdir("conv-local"),
        }
        assert link.sessions
        assert await link.session("conv-local", "s-1") == {"s-1.jsonl": "b25lCg=="}
        resolved = await link.resolve("run1", ["/tmp/../tmp"])
        assert resolved == [str(Path("/tmp").resolve())]

        async with aiohttp.ClientSession() as session:
            async with session.get(url + "/hooks/runner/install.sh") as response:
                script = await response.text()
            async with session.get(
                url + "/hooks/runner/aios_runner-2.0.0-py3-none-any.whl"
            ) as wheel:
                assert await wheel.read() == b"wheel"
            async with session.post(
                url + "/hooks/runner/join", json={"token": token, "public_key": "x" * 44}
            ) as again:
                assert again.status == 404
        assert "aios_runner-2.0.0-py3-none-any.whl" in script
        assert "claude-agent-sdk==" in script
    finally:
        if client_task is not None:
            client_task.cancel()
        await server.close()
