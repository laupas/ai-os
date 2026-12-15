from aios.channels.channel_directory import ChannelDirectory
from aios.channels.thread_starter import ThreadStarter
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.reach import Reach
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.workflows.run_places import RunPlaces
from tests.fakes.fake_channel import FakeChannel


class _StartingChannel(FakeChannel, ThreadStarter):
    def __init__(self, name: str) -> None:
        super().__init__(name)
        self.opened: list[str] = []

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        self.opened.append(text)
        return ChannelBinding(channel=self.name, address=address, thread=text)


NAMES = ["web", "slack", "teams", "signal"]


def _directory() -> tuple[ChannelDirectory, dict[str, _StartingChannel]]:
    made = {name: _StartingChannel(name) for name in NAMES}
    factories = {name: (lambda c=channel: c) for name, channel in made.items()}
    return ChannelDirectory(factories, NAMES), made  # type: ignore[arg-type]


def _user(reach: Reach | None = None, on: tuple[str, ...] = ("web", "slack", "teams")) -> User:
    return User(
        id="alice",
        name="Alice",
        accounts=[ChannelAccount(channel=name, address="alice") for name in on],
        reach=reach or Reach(),
    )


async def _opened(user: User, **kwargs: object) -> set[str]:
    directory, _ = _directory()
    bindings = await ThreadOpener(directory).open(user, "run", **kwargs)  # type: ignore[arg-type]
    return {b.channel for b in bindings}


async def test_without_a_choice_every_channel_the_user_is_on_gets_the_run() -> None:
    assert await _opened(_user()) == {"web", "slack", "teams"}  # not signal: no account


async def test_the_users_choice_for_runs_plus_the_console() -> None:
    assert await _opened(_user(Reach(runs=["teams"]))) == {"web", "teams"}


async def test_an_empty_choice_is_the_console_only() -> None:
    assert await _opened(_user(Reach(runs=[]))) == {"web"}


async def test_a_trigger_s_channels_override_the_users_choice() -> None:
    assert await _opened(_user(Reach(runs=[])), channels=["slack"]) == {"web", "slack"}


async def test_questions_follow_their_own_choice() -> None:
    user = _user(Reach(runs=[], questions=["slack"]))
    assert await _opened(user, kind=ReachKind.QUESTIONS) == {"web", "slack"}
    assert await _opened(user) == {"web"}


async def test_a_choice_nobody_can_reach_falls_back_to_every_channel() -> None:
    user = _user(Reach(runs=["signal"]), on=("slack", "teams"))  # no console, no signal
    assert await _opened(user) == {"slack", "teams"}


async def test_a_workflow_question_skips_the_console_it_already_has() -> None:
    directory, made = _directory()
    places = RunPlaces(directory)

    quiet = _user(Reach(questions=[]))
    assert await places.reach(quiet, "run", skip=["web"]) == []
    assert made["web"].opened == []  # nothing opened and dropped again

    chosen = _user(Reach(questions=["teams"]))
    bindings = await places.reach(chosen, "run", skip=["web"])
    assert [b.channel for b in bindings] == ["teams"]
    assert made["web"].opened == [] and made["slack"].opened == []


async def test_owner_notices_follow_the_owners_choice_for_system() -> None:
    from aios.channels.owner_notice import OwnerNotice
    from aios.storage.collection import Collection
    from aios.storage.collection_definition import CollectionDefinition
    from aios.storage.in_memory_document_store import InMemoryDocumentStore
    from aios.users.default_groups import DefaultGroups

    directory, made = _directory()
    users: Collection[User] = Collection(
        CollectionDefinition(name="users", entity=User), InMemoryDocumentStore()
    )
    owner = _user(Reach(system=["teams"])).model_copy(update={"group_ids": [DefaultGroups.OWNER]})
    await users.put(owner)
    await users.put(_user().model_copy(update={"id": "bob", "name": "Bob"}))  # not an owner

    await OwnerNotice(users, directory).send("started")

    assert made["teams"].opened == ["started"] and made["web"].opened == ["started"]
    assert made["slack"].opened == []
