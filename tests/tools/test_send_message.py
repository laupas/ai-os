import pytest

from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.config.ai_notice_config import AiNoticeConfig
from aios.conversations.conversation_opener import ConversationOpener
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.team import Team
from aios.messaging.delivery_result import DeliveryResult
from aios.messaging.sender_directory import SenderDirectory
from aios.tools.message_footer import MessageFooter
from aios.tools.message_recipients import MessageRecipients
from aios.tools.send_message_approval_rule import SendMessageApprovalRule
from aios.tools.send_message_tool import SendMessageTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from tests.fakes.fake_sender import FakeSender
from tests.fakes.world import World

TOOL = SendMessageApprovalRule.TOOL


def _call(world: World, recipient: str, via: str = "signal") -> ToolCall:
    return ToolCall(
        tool_name=TOOL,
        tool_input={"recipient": recipient, "via": via, "text": "late"},
        user=world.alice,
        conversation_id="c1",
    )


async def test_rule_asks_for_an_untrusted_recipient() -> None:
    world = await World().setup()
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    decision = rule.evaluate(_call(world, "edi"))
    assert decision is not None and decision.verdict is PolicyVerdict.ASK
    assert "+41000000002" in decision.question


async def test_rule_allows_a_trusted_recipient() -> None:
    world = await World().setup()
    await world.users.put(world.bob.model_copy(update={"group_ids": ["trusted_contact"]}))
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    decision = rule.evaluate(_call(world, "Bob"))
    assert decision is not None and decision.verdict is PolicyVerdict.ALLOW


async def test_rule_denies_unknown_recipient_or_missing_account() -> None:
    world = await World().setup()
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    assert rule.evaluate(_call(world, "Nobody")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]
    assert rule.evaluate(_call(world, "Bob", "mail")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]


async def test_rule_ignores_other_tools() -> None:
    world = await World().setup()
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    call = _call(world, "Bob").model_copy(update={"tool_name": "mcp__aios__data_query"})
    assert rule.evaluate(call) is None


def _tool(
    world: World, sender: FakeSender, notice: AiNoticeConfig | None = None
) -> SendMessageTool:
    senders = SenderDirectory({sender.name: lambda: sender}, [sender.name])
    return SendMessageTool(
        MessageRecipients(world.users, world.teams),
        senders,
        world.recorder,
        ConversationOpener(world.resolver, world.recorder),
        MessageFooter(lambda: notice or AiNoticeConfig(message_footer="")),
    )


class ChatSender(FakeSender):
    """A sender on a chat channel: each message opens a thread to reply in."""

    async def send(
        self, account: ChannelAccount, text: str, subject: str | None = None
    ) -> DeliveryResult:
        await super().send(account, text, subject)
        binding = ChannelBinding(
            channel=self.name, address="a:chat", thread=f"chat-{len(self.sent)}"
        )
        return DeliveryResult(ok=True, binding=binding)


def _context(world: World) -> ToolContext:
    return ToolContext(
        conversation_id="c1",
        user=world.alice,
        binding=ChannelBinding(channel="fake", address="room", thread="t"),
    )


async def test_tool_sends_to_the_users_account_and_records_it() -> None:
    world = await World().setup()
    sender = FakeSender()
    result = await _tool(world, sender).run(
        {"recipient": "Edi", "via": "signal", "text": "late"}, _context(world)
    )
    assert result == "Sent to Bob via signal."
    assert sender.sent[0][0].address == "+41000000002"
    [record] = await world.recorder.history("c1")
    assert record.role is MessageRole.TOOL and "sent" in record.text


async def test_tool_reports_a_failed_delivery() -> None:
    world = await World().setup()
    with pytest.raises(ToolError, match="boom"):
        await _tool(world, FakeSender(ok=False)).run(
            {"recipient": "Bob", "via": "signal", "text": "x"}, _context(world)
        )
    [record] = await world.recorder.history("c1")
    assert "FAILED" in record.text


async def _sales(world: World, *user_ids: str) -> None:
    await world.teams.put(Team(id="sales", name="Sales"))
    for user_id in user_ids:
        user = world.users.get(user_id)
        assert user is not None
        await world.users.put(user.model_copy(update={"team_ids": ["sales"]}))


async def test_a_team_message_is_asked_once_naming_everyone() -> None:
    world = await World().setup()
    await _sales(world, "alice", "bob")
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    for recipient in ("team:sales", "Sales"):
        decision = rule.evaluate(_call(world, recipient))
        assert decision is not None and decision.verdict is PolicyVerdict.ASK
        assert "the team Sales" in decision.question
        assert "+41000000001" in decision.question and "+41000000002" in decision.question


async def test_a_team_of_trusted_members_gets_it_directly() -> None:
    world = await World().setup()
    await _sales(world, "alice")
    rule = SendMessageApprovalRule(MessageRecipients(world.users, world.teams), world.authorizer)
    decision = rule.evaluate(_call(world, "team:sales"))
    assert decision is not None and decision.verdict is PolicyVerdict.ALLOW
    assert rule.evaluate(_call(world, "team:nope")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]
    assert rule.evaluate(_call(world, "team:sales", "mail")).verdict is PolicyVerdict.DENY  # type: ignore[union-attr]


async def test_a_team_message_reaches_each_member_with_an_account() -> None:
    world = await World().setup()
    await _sales(world, "alice", "bob")
    bob = world.users.get("bob")
    assert bob is not None
    await world.users.put(
        bob.model_copy(update={"accounts": [a for a in bob.accounts if a.channel != "signal"]})
    )
    sender = FakeSender()
    result = await _tool(world, sender).run(
        {"recipient": "team:sales", "via": "signal", "text": "standup"}, _context(world)
    )
    assert result == ("Sent to the team Sales via signal: Alice. No signal account: Bob.")
    assert [account.address for account, *_ in sender.sent] == ["+41000000001"]


async def test_a_user_named_like_a_team_wins() -> None:
    world = await World().setup()
    await world.teams.put(Team(id="bob", name="Bob"))
    found = MessageRecipients(world.users, world.teams).find("Bob")
    assert found is not None and not found.team
    team = MessageRecipients(world.users, world.teams).find("team:bob")
    assert team is not None and team.team


async def test_a_message_on_a_chat_channel_opens_a_conversation_of_the_recipients() -> None:
    world = await World().setup()
    bob = world.users.get("bob")
    assert bob is not None
    await world.users.put(
        bob.model_copy(
            update={"accounts": [*bob.accounts, ChannelAccount(channel="teams", address="bob-oid")]}
        )
    )
    result = await _tool(world, ChatSender("teams")).run(
        {"recipient": "Bob", "via": "teams", "text": "Can you review the offer?"}, _context(world)
    )
    assert result == "Sent to Bob via teams."
    binding = ChannelBinding(channel="teams", address="a:chat", thread="chat-1")
    conversation = world.resolver.find(binding)
    assert conversation is not None
    assert conversation.participants == ["bob"]
    assert conversation.opened_with is not None
    assert conversation.opened_with.sender_name == "Alice"
    assert conversation.opened_with.via == "teams"
    [opening] = await world.recorder.history(conversation.id)
    assert opening.role is MessageRole.ASSISTANT and opening.text == "Can you review the offer?"
    [record] = await world.recorder.history("c1")
    assert record.role is MessageRole.TOOL


async def test_a_message_without_a_thread_opens_no_conversation() -> None:
    world = await World().setup()
    await _tool(world, FakeSender()).run(
        {"recipient": "Bob", "via": "signal", "text": "late"}, _context(world)
    )
    assert world.conversations.all() == []


async def test_every_message_says_an_ai_wrote_it_for_whom() -> None:
    world = await World().setup()
    sender = FakeSender()
    await _tool(world, sender, AiNoticeConfig()).run(
        {"recipient": "Bob", "via": "signal", "text": "late"}, _context(world)
    )
    text = sender.sent[0][1]
    assert text.startswith("late\n\n")
    assert "AI assistant on behalf of Alice" in text
    [record] = await world.recorder.history("c1")
    assert "AI assistant" in record.text


async def test_the_footer_is_configurable_and_can_be_switched_off() -> None:
    world = await World().setup()
    sender = FakeSender()
    await _tool(world, sender, AiNoticeConfig(message_footer="KI für {user}")).run(
        {"recipient": "Bob", "via": "signal", "text": "late"}, _context(world)
    )
    await _tool(world, sender, AiNoticeConfig(message_footer=" ")).run(
        {"recipient": "Bob", "via": "signal", "text": "late"}, _context(world)
    )
    assert sender.sent[0][1].endswith("_KI für Alice_")
    assert sender.sent[1][1] == "late"


async def test_description_names_the_language_to_write_in() -> None:
    from aios.entities.users.language import Language
    from aios.users.user_language import UserLanguage

    world = await World().setup()
    await world.users.put(world.bob.model_copy(update={"language": Language.PL}))
    sender = FakeSender()
    senders = SenderDirectory({sender.name: lambda: sender}, [sender.name])
    tool = SendMessageTool(
        MessageRecipients(world.users, world.teams),
        senders,
        world.recorder,
        ConversationOpener(world.resolver, world.recorder),
        MessageFooter(lambda: AiNoticeConfig(message_footer="")),
        users=world.users,
        languages=UserLanguage(lambda: Language.DE),
    )
    text = tool.description_for(_context(world))
    assert "recipient's language: German, except for Bob (Polish)." in text
    assert "Alice (" not in text


def test_the_default_footer_is_in_the_recipients_language_and_a_set_one_as_it_is() -> None:
    from aios.entities.users.language import Language

    default = MessageFooter(lambda: AiNoticeConfig())
    assert default.add("Hallo", "Alice", Language.DE).endswith(
        "_Von einem KI-Assistenten im Auftrag von Alice geschrieben._"
    )
    assert default.add("Hi", "Alice").endswith("_Written by an AI assistant on behalf of Alice._")
    own = MessageFooter(lambda: AiNoticeConfig(message_footer="Sent by {user}'s AI."))
    assert own.add("Ciao", "Alice", Language.IT).endswith("_Sent by Alice's AI._")


async def test_without_via_each_recipient_gets_it_the_way_they_chose() -> None:
    from aios.entities.users.reach import Reach

    world = await World().setup()
    bob = world.users.get("bob")
    assert bob is not None
    mail = ChannelAccount(channel="mail", address="bob@example.org")
    await world.users.put(
        bob.model_copy(
            update={"accounts": [*bob.accounts, mail], "reach": Reach(messages=["mail"])}
        )
    )
    signal, mailer = FakeSender("signal"), FakeSender("mail")
    senders = SenderDirectory(
        {"signal": lambda: signal, "mail": lambda: mailer}, ["signal", "mail"]
    )
    tool = SendMessageTool(
        MessageRecipients(world.users, world.teams),
        senders,
        world.recorder,
        ConversationOpener(world.resolver, world.recorder),
        MessageFooter(lambda: AiNoticeConfig(message_footer="")),
    )

    assert await tool.run({"recipient": "Bob", "text": "hi"}, _context(world)) == (
        "Sent to Bob via mail."
    )
    assert await tool.run({"recipient": "Alice", "text": "hi"}, _context(world)) == (
        "Sent to Alice via signal."  # no choice: the first way that reaches her
    )
    named = await tool.run({"recipient": "Bob", "via": "signal", "text": "hi"}, _context(world))
    assert named == "Sent to Bob via signal."  # a named way wins over the choice
    assert len(mailer.sent) == 1 and len(signal.sent) == 2


async def test_the_rule_names_the_way_each_recipient_gets_it() -> None:
    from aios.entities.users.reach import Reach
    from aios.tools.message_routes import MessageRoutes

    world = await World().setup()
    await _sales(world, "alice", "bob")
    bob = world.users.get("bob")
    assert bob is not None
    mail = ChannelAccount(channel="mail", address="bob@example.org")
    await world.users.put(
        bob.model_copy(
            update={"accounts": [*bob.accounts, mail], "reach": Reach(messages=["mail"])}
        )
    )
    senders = SenderDirectory({"signal": FakeSender, "mail": FakeSender}, ["signal", "mail"])
    rule = SendMessageApprovalRule(
        MessageRecipients(world.users, world.teams), world.authorizer, MessageRoutes(senders)
    )
    call = _call(world, "team:sales").model_copy(
        update={"tool_input": {"recipient": "team:sales", "text": "late"}}
    )
    decision = rule.evaluate(call)
    assert decision is not None and decision.verdict is PolicyVerdict.ASK
    assert "signal: +41000000001" in decision.question
    assert "mail: bob@example.org" in decision.question
