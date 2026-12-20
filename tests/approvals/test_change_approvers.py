from datetime import UTC, datetime

from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from tests.web.console import Console


def _asking(change: ApprovalChange) -> Approval:
    return Approval(
        id="q",
        conversation_id="c",
        binding=ChannelBinding(channel="web", address="x", thread="t"),
        question="Change?",
        options=["Yes", "No"],
        approver_permission=Permission.ADMINISTER,
        change=change,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


def _trigger(user_id: str, **more: object) -> ApprovalChange:
    document = {"id": "t", "user_id": user_id, "cron": ["0 * * * *"], "prompt": "Hi", **more}
    return ApprovalChange(kind="data:triggers", name="t", action="save", document=document)


async def test_ones_own_trigger_is_ones_own_to_approve(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.world.users.get("bob")
        assert bob is not None
        judge = c.world.judge
        assert not judge.may_answer(bob, _asking(_trigger("bob")))
        await c.grant("member", Permission.MANAGE_TRIGGERS)
        bob = bob.model_copy(update={"group_ids": ["member"]})
        await c.world.users.put(bob)
        assert judge.may_answer(bob, _asking(_trigger("bob")))
        assert not judge.may_answer(bob, _asking(_trigger("alice")))
        assert not judge.may_answer(bob, _asking(_trigger("bob", sync="qms")))
        await c.grant("member", Permission.MANAGE_SYNC)
        assert judge.may_answer(bob, _asking(_trigger("alice", sync="qms")))


async def test_a_skill_and_a_connector_by_whoever_could_change_them(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.world.users.get("bob")
        assert bob is not None
        bob = bob.model_copy(update={"group_ids": ["member"]})
        await c.world.users.put(bob)
        skill = _asking(ApprovalChange(kind="skills", name="s", action="delete"))
        connector = _asking(ApprovalChange(kind="connectors", name="mail", action="delete"))
        judge = c.world.judge
        assert not judge.may_answer(bob, skill) and not judge.may_answer(bob, connector)
        await c.grant("member", Permission.MANAGE_SKILLS)
        assert judge.may_answer(bob, skill)
        await c.grant("member", Permission.MANAGE_CONNECTORS)
        assert judge.may_answer(bob, connector)
        c.world.activations.enforced = True  # a powerful right: only while activated
        assert not judge.may_answer(bob, connector) and judge.may_answer(bob, skill)


async def test_the_configurator_asks_whoever_could_activate_administer(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.world.activations.enforced = True
        alice = c.world.users.get("alice")
        assert alice is not None
        change = ApprovalChange(kind="connectors", name="mail", action="delete")
        assert c.config_checks.why_administrator(alice, change) is None
