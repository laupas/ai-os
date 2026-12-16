from aios.consolidation.consolidation_mark import AGENT, MARK
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_outcome import ConsolidationOutcome
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory_kind import MemoryKind
from tests.consolidation.harness import Harness


def _statuses(run) -> list[tuple[str, str]]:  # type: ignore[no-untyped-def]
    return [(c.action.value, c.status.value) for c in run.changes]


async def test_a_user_with_nothing_new_costs_nothing(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()

    run = await h.run()

    assert run.outcome is ConsolidationOutcome.SKIPPED
    assert h.engine.requests == []
    assert run.tokens.total == 0


async def test_the_pass_runs_hidden_as_the_user_with_the_memory_agent(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "bob", "I prefer short answers", "Sure.")
    h.engine.plan(add=[])

    run = await h.run("bob")

    request = h.engine.requests[0]
    assert request.user.id == "bob"
    assert request.conversation.agent == AGENT
    assert request.trigger_id == MARK and h.engine.marks == [MARK]
    assert h.world.conversations.filter(lambda c: c.trigger_id == MARK) == []  # deleted after
    assert run.outcome is ConsolidationOutcome.NOTHING
    assert (run.tokens.total, run.cost_usd) == (980, 0.02)


async def test_an_opted_in_user_s_own_changes_apply_at_once_and_can_be_undone(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.opt_in("alice")
    await h.memory("tea", "Likes tea", subject="Drinks")
    await h.memory("tea2", "Drinks tea in the morning", subject="Drinks")
    await h.memory("city", "Lives in Zurich", subject="Home")
    await h.chat("c1", "alice", "I moved to Basel last week. Anna Meier is my new CFO.", "Noted.")
    h.engine.plan(
        add=[{"kind": "person", "subject": "Anna Meier", "text": "Alice's CFO", "scope": "own"}],
        merge=[{"ids": ["tea", "tea2"], "text": "Likes tea, mostly in the morning"}],
        remove=[{"id": "city", "reason": "moved to Basel"}],
    )

    run = await h.run()

    assert _statuses(run) == [("add", "applied"), ("merge", "applied"), ("remove", "applied")]
    assert h.memories.get("tea") is not None and h.memories.get("tea").text.startswith("Likes tea,")  # type: ignore[union-attr]
    assert h.memories.get("tea2") is None and h.memories.get("city") is None
    added = h.memories.get(run.changes[0].created_id or "")
    assert added is not None and added.kind is MemoryKind.PERSON and added.user_id == "alice"
    assert added.source is not None and added.source.channel == "consolidation"
    assert len(h.versions.all()) == 3  # tea, tea2, city as they were
    assert h.slack.opened == []  # nothing waits for her, so nothing is sent
    entries = await h.trail.entries()
    assert {(e.item, e.action.value) for e in entries} >= {
        ("tea", "changed"),
        ("tea2", "deleted"),
        ("city", "deleted"),
    }
    assert all("Likes tea" not in (e.detail or "") for e in entries)  # no values

    alice = h.user("alice")
    for change in run.changes:
        await h.applier.undo(run, change, alice)

    assert h.memories.get("tea").text == "Likes tea"  # type: ignore[union-attr]
    assert h.memories.get("tea2") is not None and h.memories.get("city") is not None
    assert h.memories.get(run.changes[0].created_id or "") is None


async def test_without_the_opt_in_changes_wait_and_the_user_is_told(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.memory("city", "Lives in Zurich", subject="Home")
    await h.chat("c1", "alice", "I moved to Basel", "Noted.")
    h.engine.plan(
        add=[{"kind": "preference", "subject": "Home", "text": "Lives in Basel"}],
        remove=[{"id": "city", "reason": "moved to Basel"}],
    )

    run = await h.run()

    assert _statuses(run) == [("add", "pending"), ("remove", "pending")]
    assert h.memories.get("city") is not None
    assert len(h.memories.all()) == 1
    assert len(h.slack.opened) == 1
    told = h.slack.opened[0]
    assert "2 changes" in told and "Lives in Basel" in told
    assert f"https://aios.example/#/memories?review={run.id}" in told
    assert not h.approvers.may_decide(h.user("bob"), run, run.changes[0])  # hers alone

    accepted = await h.applier.apply(run, run.changes[1], by=h.user("alice"))
    assert accepted.status is ConsolidationStatus.ACCEPTED and accepted.decided_by == "alice"
    assert h.memories.get("city") is None


async def test_shared_memories_always_wait_for_an_approver(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.opt_in("bob")
    await h.memory("team-tool", "Sales uses Pipedrive", user_id=None, team_id="sales")
    await h.memory("own", "Likes coffee", user_id="bob")
    await h.chat("c1", "bob", "Sales moved to HubSpot", "Ok.")
    h.engine.plan(
        add=[
            {
                "text": "Sales uses HubSpot",
                "kind": "topic",
                "subject": "CRM",
                "scope": "team:sales",
            },
            {"text": "Ops uses Jira", "scope": "team:ops"},
            {"text": "Office closes at 18:00", "scope": "everyone"},
        ],
        merge=[{"ids": ["own", "team-tool"], "text": "mixed"}],
        remove=[{"id": "team-tool"}],
    )

    run = await h.run("bob")

    scopes = [(c.scope, c.status) for c in run.changes]
    assert scopes == [
        (ConsolidationScope.TEAM, ConsolidationStatus.PENDING),
        (ConsolidationScope.TEAM, ConsolidationStatus.DROPPED),  # not a team of Bob's
        (ConsolidationScope.EVERYONE, ConsolidationStatus.PENDING),
        (ConsolidationScope.TEAM, ConsolidationStatus.PENDING),  # touches a team memory
        (ConsolidationScope.TEAM, ConsolidationStatus.PENDING),
    ]
    assert h.memories.get("team-tool") is not None and h.memories.get("own") is not None
    bob, alice = h.user("bob"), h.user("alice")
    assert not h.approvers.may_decide(bob, run, run.changes[0])  # Bob lacks the right
    assert h.approvers.may_decide(alice, run, run.changes[0])  # an owner administers


async def test_a_proposed_credential_is_never_stored(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.opt_in("alice")
    await h.memory("wifi", "The office wifi is called Gast", subject="Wifi")
    await h.chat("c1", "alice", "remember the wifi password is Sunny-Day-42", "Ok.")
    h.engine.plan(
        add=[
            {"subject": "Wifi", "text": "The wifi password is Sunny-Day-42"},
            {"subject": "AWS", "text": "Key AKIAIOSFODNN7EXAMPLE for the backups"},
            {"subject": "Bank", "text": "Pays rent from CH93 0076 2011 6238 5295 7"},
            {"subject": "Likes", "text": "Likes hiking", "reason": "said password: Zebra-Quartz-9"},
        ],
        merge=[{"ids": ["wifi"], "text": "Wifi Gast, password: Sunny-Day-42"}],
    )

    run = await h.run()

    assert [c.status for c in run.changes] == [
        ConsolidationStatus.DROPPED,
        ConsolidationStatus.DROPPED,
        ConsolidationStatus.DROPPED,
        ConsolidationStatus.APPLIED,
        ConsolidationStatus.DROPPED,
    ]
    assert all(c.text is None for c in run.changes if c.status is ConsolidationStatus.DROPPED)
    stored = h.stored()
    for secret in ("Sunny-Day-42", "AKIAIOSFODNN7EXAMPLE", "6238 5295", "Zebra-Quartz"):
        assert secret not in stored
    assert h.memories.get("wifi").text == "The office wifi is called Gast"  # type: ignore[union-attr]


async def test_names_the_user_cannot_see_and_repeats_are_dropped(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.opt_in("alice")
    await h.memory("bobs", "Bob's secret project", user_id="bob")
    await h.memory("tea", "Likes tea", subject="Drinks")
    await h.chat("c1", "alice", "hello", "hi")
    h.engine.plan(
        add=[{"kind": "preference", "subject": "drinks", "text": "likes tea"}],
        merge=[{"ids": ["tea", "bobs"], "text": "x"}],
        remove=[{"id": "bobs"}, {"id": "nope"}],
    )

    run = await h.run()

    assert {c.status for c in run.changes} == {ConsolidationStatus.DROPPED}
    assert run.outcome is ConsolidationOutcome.NOTHING
    assert h.memories.get("bobs") is not None


async def test_a_failed_turn_is_recorded_and_the_same_messages_are_read_again(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "alice", "I moved to Basel", "Noted.")
    h.engine.fail = TurnFailedError("Claude is overloaded")

    failed = await h.run()

    assert failed.outcome is ConsolidationOutcome.FAILED
    assert "overloaded" in (failed.error or "")
    assert failed.read_until is None
    h.engine.fail = None
    h.engine.plan(add=[])
    again = await h.run()
    assert "I moved to Basel" in h.prompt()
    assert again.outcome is ConsolidationOutcome.NOTHING
    assert again.read_until is not None


async def test_the_next_pass_starts_where_the_last_one_stopped(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "alice", "first conversation", "ok")
    h.engine.plan(add=[])
    await h.run()
    await h.chat("c2", "alice", "second conversation", "ok")

    await h.run()

    assert "second conversation" in h.prompt() and "first conversation" not in h.prompt()
    skipped = await h.run()
    assert skipped.outcome is ConsolidationOutcome.SKIPPED
    assert len(h.engine.requests) == 2
    assert skipped.read_until is not None  # carried on, so the next pass still knows


async def test_an_unreadable_answer_fails_the_pass(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "alice", "hello", "hi")
    h.engine.reply = "I looked but will not answer in JSON."

    run = await h.run()

    assert run.outcome is ConsolidationOutcome.FAILED
    assert run.changes == [] and run.tokens.total == 980


async def test_a_change_of_a_memory_after_the_proposal_makes_it_outdated(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.memory("city", "Lives in Zurich", subject="Home")
    await h.chat("c1", "alice", "I moved", "ok")
    h.engine.plan(remove=[{"id": "city"}])
    run = await h.run()
    city = h.memories.get("city")
    assert city is not None
    await h.memories.put(
        city.model_copy(update={"text": "Lives in Bern", "updated_at": h.world.clock.now()})
    )

    done = await h.applier.apply(run, run.changes[0], by=h.user("alice"))

    assert done.status is ConsolidationStatus.OUTDATED
    assert h.memories.get("city") is not None
    assert run.changes[0].action is ConsolidationAction.REMOVE
