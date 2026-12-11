import os
from datetime import UTC, datetime, timedelta

import pytest

from aios.audit.audit_trail import AuditTrail
from aios.cleanup.approval_cleanup import ApprovalCleanup
from aios.cleanup.audit_cleanup import AuditCleanup
from aios.cleanup.cleanup_job import CleanupJob
from aios.cleanup.cleanup_part import CleanupPart
from aios.cleanup.cleanup_state_file import CleanupStateFile
from aios.cleanup.conversation_cleanup import ConversationCleanup
from aios.cleanup.message_cleanup import MessageCleanup
from aios.cleanup.transcript_cleanup import TranscriptCleanup
from aios.cleanup.usage_cleanup import UsageCleanup
from aios.cleanup.workflow_run_cleanup import WorkflowRunCleanup
from aios.common.id_generator import IdGenerator
from aios.config.cleanup_config import CleanupConfig
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.image_store import ImageStore
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.turn_canceller import TurnCanceller
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.artifacts.artifact_ref import ArtifactRef
from aios.entities.audit.audit_action import AuditAction
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message_role import MessageRole
from aios.entities.workflows.run_status import RunStatus
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.usage.usage_log import UsageLog
from tests.fakes.fake_clock import FakeClock

NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
BINDING = ChannelBinding(channel="web", address="alice", thread="t")


class Place:
    """Conversations, their messages, approvals and runs over in-memory storage."""

    def __init__(self) -> None:
        self.store = InMemoryDocumentStore()
        self.log = InMemoryAppendLog()
        self.clock = FakeClock()
        self.conversations: Collection[Conversation] = Collection(
            CollectionDefinition(name="conversations", entity=Conversation), self.store
        )
        self.approvals: Collection[Approval] = Collection(
            CollectionDefinition(name="approvals", entity=Approval), self.store
        )
        self.runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-runs", entity=WorkflowRun), self.store
        )
        self.recorder = MessageRecorder(self.log, self.clock, IdGenerator())
        self.artifacts = ArtifactStore(self.store)
        self.images = ImageStore(self.store, None, IdGenerator())  # type: ignore[arg-type]
        self.deleter = ConversationDeleter(
            self.conversations, self.recorder, TurnCanceller(), self.artifacts, self.images
        )

    async def conversation(self, cid: str, days_ago: int) -> None:
        at = NOW - timedelta(days=days_ago)
        await self.conversations.put(Conversation(id=cid, created_at=at, updated_at=at))

    async def message(self, cid: str, days_ago: int, text: str, artifact: str | None = None):
        self.clock._now = NOW - timedelta(days=days_ago)  # noqa: SLF001
        ref = ArtifactRef(id=artifact, title="a", format=ArtifactFormat.HTML) if artifact else None
        return await self.recorder.record(cid, MessageRole.USER, text, "web", artifact=ref)

    async def approval(self, aid: str, cid: str, days_ago: int, status: ApprovalStatus) -> None:
        at = NOW - timedelta(days=days_ago)
        await self.approvals.put(
            Approval(
                id=aid,
                conversation_id=cid,
                binding=BINDING,
                question="?",
                options=["Yes", "No"],
                status=status,
                created_at=at,
                answered_at=at if status != ApprovalStatus.PENDING else None,
            )
        )

    async def run(self, rid: str, days_ago: int, status: RunStatus, cid: str | None = None):
        at = NOW - timedelta(days=days_ago)
        await self.runs.put(
            WorkflowRun(
                id=rid,
                workflow="w",
                definition={},
                user_id="alice",
                started_by="console",
                status=status,
                conversation_id=cid,
                created_at=at,
                updated_at=at,
                finished_at=at if status.finished else None,
            )
        )


BEFORE = NOW - timedelta(days=30)


async def test_old_conversations_go_unless_something_still_waits_in_them() -> None:
    p = Place()
    for cid, age in [("old", 40), ("new", 5), ("asking", 40), ("running", 40)]:
        await p.conversation(cid, age)
        await p.message(cid, age, "hi")
    await p.approval("a1", "asking", 40, ApprovalStatus.PENDING)
    await p.run("r1", 40, RunStatus.WAITING, cid="running")

    part = ConversationCleanup(p.conversations, p.deleter, p.approvals, p.runs)
    assert await part.clean(BEFORE) == 1
    assert {c.id for c in p.conversations.all()} == {"new", "asking", "running"}
    assert await p.recorder.history("old") == []


async def test_old_messages_go_with_their_artifacts_and_the_conversation_stays() -> None:
    p = Place()
    await p.conversation("c", 60)
    await p.store.put("artifacts", "art1", {"id": "art1"})
    await p.message("c", 60, "old", artifact="art1")
    await p.message("c", 2, "new")

    part = MessageCleanup(p.conversations, p.recorder, p.artifacts, p.images)
    assert await part.clean(BEFORE) == 1
    assert [m.text for m in await p.recorder.history("c")] == ["new"]
    assert await p.store.get("artifacts", "art1") is None
    assert p.conversations.get("c") is not None


async def test_only_finished_runs_and_answered_approvals_go() -> None:
    p = Place()
    await p.run("done", 40, RunStatus.DONE)
    await p.run("failed-new", 5, RunStatus.FAILED)
    await p.run("waiting", 40, RunStatus.WAITING)
    await p.approval("answered", "c", 40, ApprovalStatus.ANSWERED)
    await p.approval("expired", "c", 40, ApprovalStatus.EXPIRED)
    await p.approval("open", "c", 40, ApprovalStatus.PENDING)

    assert await WorkflowRunCleanup(p.runs).clean(BEFORE) == 1
    assert {r.id for r in p.runs.all()} == {"failed-new", "waiting"}
    assert await ApprovalCleanup(p.approvals).clean(BEFORE) == 2
    assert [a.id for a in p.approvals.all()] == ["open"]


async def test_audit_entries_and_usage_months_before_the_limit_go() -> None:
    log = InMemoryAppendLog()
    clock = FakeClock()
    trail = AuditTrail(log, clock)
    clock._now = NOW - timedelta(days=40)  # noqa: SLF001
    await trail.record("users", "bob", AuditAction.CHANGED)
    clock._now = NOW  # noqa: SLF001
    await trail.record("users", "eve", AuditAction.CHANGED)
    assert await AuditCleanup(log).clean(BEFORE) == 1
    assert [e.item for e in await trail.entries()] == ["eve"]

    for month in ["2026-09", "2026-10", "2026-11"]:
        await log.append(f"usage/{month}", {"x": 1})
    assert await UsageCleanup(UsageLog(log)).clean(datetime(2026, 11, 5, tzinfo=UTC)) is None
    assert await log.read_all("usage/2026-09") == []
    assert await log.read_all("usage/2026-10") == []
    assert await log.read_all("usage/2026-11") == [{"x": 1}]


async def test_transcripts_unchanged_since_the_limit_go_and_nothing_else(tmp_path) -> None:
    project = tmp_path / "projects" / "-app"
    project.mkdir(parents=True)
    old_id, new_id = "00326587-3f82-4acb-883f-717db13753e6", "0b644f41-310c-477c-ac77-932b62760896"
    old, new, other = project / f"{old_id}.jsonl", project / f"{new_id}.jsonl", project / "memory"
    (project / old_id).mkdir()
    (project / old_id / "sub.jsonl").write_text("{}")
    other.mkdir()
    for path in [old, new]:
        path.write_text("{}")
    stamp = (NOW - timedelta(days=40)).timestamp()
    for path in [old, project / old_id / "sub.jsonl", project / old_id, other]:
        os.utime(path, (stamp, stamp))

    assert await TranscriptCleanup(tmp_path).clean(BEFORE) == 1
    assert sorted(p.name for p in project.iterdir()) == [f"{new_id}.jsonl", "memory"]


async def test_transcripts_are_left_alone_without_a_claude_config_dir() -> None:
    with pytest.raises(RuntimeError, match="CLAUDE_CONFIG_DIR"):
        await TranscriptCleanup(None).clean(BEFORE)


class Counting(CleanupPart):
    def __init__(self, key: str, result: int | None = 3, fails: bool = False) -> None:
        self.key = key
        self.result = result
        self.fails = fails
        self.befores: list[datetime] = []

    async def clean(self, before: datetime) -> int | None:
        self.befores.append(before)
        if self.fails:
            raise OSError("disk gone")
        return self.result


def _job(tmp_path, parts, config: CleanupConfig):
    clock = FakeClock()
    log = InMemoryAppendLog()
    holder = {"config": config}
    job = CleanupJob(
        parts,
        CleanupStateFile(tmp_path / "cleanup.json"),
        AuditTrail(log, clock),
        clock,
        lambda: holder["config"],
        lambda: "Europe/Zurich",
    )
    return job, clock, log, holder


async def test_a_run_cleans_only_the_kinds_with_days_and_goes_on_past_a_failure(tmp_path) -> None:
    messages, runs, audit = (
        Counting("messages", fails=True),
        Counting("workflow_runs"),
        Counting("audit"),
    )
    job, _, log, _ = _job(
        tmp_path, [messages, runs, audit], CleanupConfig(messages=7, workflow_runs=30)
    )
    outcome = await job.run_now()
    assert outcome.removed == {"workflow_runs": 3}
    assert outcome.errors == {"messages": "disk gone"}
    assert audit.befores == []
    assert runs.befores[0] == outcome.ran_at - timedelta(days=30)
    recorded = await log.read_all("audit")
    assert [(r["area"], r["item"], r["detail"]) for r in recorded] == [
        ("cleanup", "workflow_runs", "older than 30 days: 3 deleted")
    ]
    assert job.status()["last"]["removed"] == {"workflow_runs": 3}


async def test_switched_on_it_waits_for_the_schedule_and_never_runs_at_once(tmp_path) -> None:
    runs = Counting("workflow_runs")
    job, clock, _, holder = _job(tmp_path, [runs], CleanupConfig(workflow_runs=30))
    await job.tick()
    assert runs.befores == [] and job.status()["next_run_at"] is None  # off

    holder["config"] = CleanupConfig(enabled=True, workflow_runs=30)
    await job.tick()
    await job.tick()
    assert runs.befores == []
    assert job.status()["next_run_at"] is not None

    clock.advance(timedelta(days=1))
    await job.tick()
    assert len(runs.befores) == 1
    await job.tick()
    assert len(runs.befores) == 1  # the next one is tomorrow at 03:30


def test_the_config_takes_no_nonsense() -> None:
    with pytest.raises(ValueError):
        CleanupConfig(messages=0)
    with pytest.raises(ValueError):
        CleanupConfig(cron=["every day"])
    assert CleanupConfig().days("conversations") is None
