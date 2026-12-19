from aios.steering.steer import Steer
from aios.steering.steering_inbox import SteeringInbox


def _steer(text: str, user: str = "alice", conversation: str = "c1") -> Steer:
    return Steer(
        id=f"{user}-{text}",
        conversation_id=conversation,
        user_id=user,
        sender_name=user.title(),
        text=text,
        notice=f"Got it: {text}",
    )


def test_a_message_is_offered_only_to_a_turn_of_its_sender() -> None:
    inbox = SteeringInbox()
    assert not inbox.offer(_steer("no turn runs"))
    inbox.open("c1", "alice")
    assert not inbox.offer(_steer("not my turn", user="bob"))
    assert not inbox.offer(_steer("other conversation", conversation="c2"))
    assert inbox.offer(_steer("mine"))


def test_a_message_is_taken_or_withdrawn_never_both() -> None:
    inbox = SteeringInbox()
    inbox.open("c1", "alice")
    taken, left = _steer("taken"), _steer("left")
    inbox.offer(taken)
    assert [s.text for s in inbox.take("c1", "alice")] == ["taken"]
    assert not inbox.withdraw(taken)

    inbox.offer(left)
    assert inbox.withdraw(left)
    assert inbox.take("c1", "alice") == []
    assert not inbox.withdraw(left)


def test_messages_are_taken_in_order_and_only_the_users_own() -> None:
    inbox = SteeringInbox()
    inbox.open("c1", "alice")
    inbox.offer(_steer("one"))
    inbox.offer(_steer("two"))
    assert [s.text for s in inbox.take("c1", "bob")] == []
    assert [s.text for s in inbox.take("c1", "alice")] == ["one", "two"]


def test_a_message_left_when_the_turn_ends_waits_to_be_withdrawn() -> None:
    inbox = SteeringInbox()
    inbox.open("c1", "alice")
    late = _steer("late")
    inbox.offer(late)
    inbox.close("c1")
    assert not inbox.offer(_steer("after the end"))
    assert inbox.withdraw(late)


def test_what_another_agent_took_is_told_once() -> None:
    inbox = SteeringInbox()
    inbox.open("c1", "alice")
    inbox.offer(_steer("only last week"))
    inbox.take("c1", "alice", by="Researcher")
    [(agent, steers)] = inbox.handed_on("c1")
    assert agent == "Researcher" and [s.text for s in steers] == ["only last week"]
    assert inbox.handed_on("c1") == []
