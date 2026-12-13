import base64
from datetime import UTC, datetime

import pytest
from aios_runner.session_store import SessionStore

from aios.common.id_generator import IdGenerator
from aios.conversations.message_recorder import MessageRecorder
from aios.engine.claude_agent_engine import ClaudeAgentEngine
from aios.engine.conversation_history import ConversationHistory
from aios.engine.session_files import SessionFiles
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.entities.users.user import User
from aios.storage.in_memory_append_log import InMemoryAppendLog
from tests.fakes.fake_clock import FakeClock

SID = "c1e03222-3bd2-4124-90d4-aac11ee14b64"


def _b64(text: str) -> str:
    return base64.b64encode(text.encode()).decode()


def test_a_session_goes_from_ai_os_to_a_runner_and_back(tmp_path) -> None:
    here = SessionFiles(tmp_path / "claude", tmp_path / "app")
    assert SessionFiles.folder_name("/private/tmp/aios-runner-501/c_1-orch") == (
        "-private-tmp-aios-runner-501-c-1-orch"
    )
    here.write(SID, {f"{SID}.jsonl": _b64("one\n"), f"{SID}/subagents/a.jsonl": _b64("sub\n")})
    folder = tmp_path / "claude" / "projects" / SessionFiles.folder_name(str(tmp_path / "app"))
    assert (folder / f"{SID}.jsonl").read_text() == "one\n"
    files = here.read(SID)
    assert files is not None and set(files) == {f"{SID}.jsonl", f"{SID}/subagents/a.jsonl"}

    there = SessionStore(tmp_path / "runner-claude", tmp_path / "work" / "k")
    there.put(SID, files)
    back = there.get(SID)
    assert back == files
    there.put(SID, None)  # ai-os has none: the runner's own may be behind
    with pytest.raises(FileNotFoundError):
        there.get(SID)

    here.write(SID, {f"{SID}.jsonl": _b64("two\n")})  # replaces, subagents too
    assert set(here.read(SID) or {}) == {f"{SID}.jsonl"}
    here.drop(SID)
    assert here.read(SID) is None


@pytest.mark.parametrize(
    "path", ["../x.jsonl", "/etc/passwd", "other.jsonl", f"{SID}/../../x", f"{SID}"]
)
def test_only_the_session_s_own_files_are_written(tmp_path, path: str) -> None:
    files = {f"{SID}.jsonl": _b64("x"), path: _b64("y")}
    with pytest.raises(ValueError):
        SessionFiles(tmp_path / "c", tmp_path / "app").write(SID, files)
    with pytest.raises(ValueError):
        SessionStore(tmp_path / "c", tmp_path / "w").put(SID, files)
    with pytest.raises(ValueError):
        SessionFiles(tmp_path / "c", tmp_path / "app").drop("../x")


def test_a_session_too_big_to_carry_is_not_offered(tmp_path, monkeypatch) -> None:
    here = SessionFiles(tmp_path / "c", tmp_path / "app")
    here.write(SID, {f"{SID}.jsonl": _b64("x" * 100)})
    monkeypatch.setattr(SessionFiles, "MAX_BYTES", 10)
    assert here.read(SID) is None


def _request(text: str, own: bool = True) -> TurnRequest:
    now = datetime(2026, 12, 13, 10, 0, tzinfo=UTC)
    return TurnRequest(
        conversation=Conversation(id="c1", agent_session_id=SID, created_at=now, updated_at=now),
        user=User(id="alice", name="Alice"),
        binding=ChannelBinding(channel="fake", address="alice", thread="t"),
        text=text,
        own_history=own,
    )


async def test_a_session_that_is_gone_starts_again_from_the_recorded_conversation() -> None:
    recorder = MessageRecorder(InMemoryAppendLog(), FakeClock(), IdGenerator())
    await recorder.record("c1", MessageRole.USER, "Find the invoices of May.", "fake")
    await recorder.record("c1", MessageRole.ACTIVITY, "maconomy: find", "fake")
    await recorder.record("c1", MessageRole.ASSISTANT, "Three are open: 101, 102, 103.", "fake")
    await recorder.record("c1", MessageRole.USER, "Which is the oldest?", "fake")
    engine = ClaudeAgentEngine(
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        lambda: 60,
        history=ConversationHistory(recorder),
    )
    asked: list[tuple[str | None, str]] = []

    async def attempt(request, resume, on_progress, on_text):  # type: ignore[no-untyped-def]
        asked.append((resume, request.text))
        if resume is not None:
            raise RuntimeError("No conversation found with session ID")
        return TurnResult(text="101.", session_id="new")

    engine._attempt = attempt  # type: ignore[method-assign]

    async def progress(event) -> None:  # type: ignore[no-untyped-def]
        pass

    result = await engine.run_turn(_request("Which is the oldest?"), progress)
    assert result.text == "101."
    [(first, plain), (second, recalled)] = asked
    assert first == SID and plain == "Which is the oldest?"
    assert second is None and recalled.endswith(
        "[The new message follows.]\n\nWhich is the oldest?"
    )
    assert "User, " in recalled and "Find the invoices of May." in recalled
    assert "You, " in recalled and "Three are open" in recalled
    assert "maconomy: find" in recalled
    assert recalled.count("Which is the oldest?") == 1  # not twice

    asked.clear()
    await engine.run_turn(_request("Do it.", own=False), progress)  # handed-on work
    assert asked[1] == (None, "Do it.")


async def test_the_history_keeps_the_newest_that_fit() -> None:
    recorder = MessageRecorder(InMemoryAppendLog(), FakeClock(), IdGenerator())
    for i in range(10):
        await recorder.record("c1", MessageRole.USER, f"message {i} " + "x" * 50, "fake")
    text = await ConversationHistory(recorder, max_chars=200).before("c1", "new")
    assert text is not None and "message 9" in text and "message 0" not in text
    assert await ConversationHistory(recorder).before("empty", "new") is None
