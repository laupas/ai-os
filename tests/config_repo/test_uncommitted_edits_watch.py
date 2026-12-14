import subprocess

from aios.channels.owner_notice import OwnerNotice
from aios.config_repo.uncommitted_edits_watch import UncommittedEditsWatch
from aios.entities.agents.agent import Agent
from tests.config_repo.repo_world import RepoWorld

WEATHER = Agent(id="weather", description="Weather.", prompt="Say the weather.\n")


class _Owners(OwnerNotice):
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, text: str) -> None:
        self.sent.append(text)


def git(root, *args: str) -> str:  # type: ignore[no-untyped-def]
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout


async def _world(tmp_path):  # type: ignore[no-untyped-def]
    w = RepoWorld(tmp_path)
    w.repo.init()
    await w.agents.put(WEATHER)
    owners = _Owners()
    watch = UncommittedEditsWatch(w.store, owners, tmp_path / "data" / "notice.json")
    return w, owners, watch


async def test_a_lost_index_is_put_back_without_touching_a_file(tmp_path) -> None:
    w, owners, watch = await _world(tmp_path)
    git(w.root, "rm", "--quiet", "--cached", "agents/weather.md")  # as a stale index write
    assert {e["status"] for e in w.repo.uncommitted()} == {"D", "?"}

    await watch.check()

    assert w.repo.uncommitted() == []
    assert (w.root / "agents" / "weather.md").read_text().endswith("Say the weather.\n")
    assert len(owners.sent) == 1 and "nothing was lost" in owners.sent[0]


async def test_real_edits_stay_and_the_owners_are_told_once(tmp_path) -> None:
    w, owners, watch = await _world(tmp_path)
    path = w.root / "agents" / "weather.md"
    path.write_text(path.read_text().replace("Say the weather.", "Edited by hand."))
    git(w.root, "add", "agents/weather.md")  # staged, but the disk differs from HEAD
    (w.root / "agents" / "new.md").write_text("---\ndescription: n\n---\n\nNew.\n")

    await watch.check()
    await watch.check()

    assert "Edited by hand" in path.read_text()
    assert {e["path"] for e in w.repo.uncommitted()} == {"agents/weather.md", "agents/new.md"}
    assert len(owners.sent) == 1
    assert "2 file(s)" in owners.sent[0] and "1 changed, 1 new" in owners.sent[0]

    (w.root / "agents" / "other.md").write_text("---\ndescription: o\n---\n\nOther.\n")
    await watch.check()
    assert len(owners.sent) == 2  # a file not told before


async def test_edits_told_before_a_restart_are_not_told_again(tmp_path) -> None:
    w, owners, watch = await _world(tmp_path)
    (w.root / "agents" / "new.md").write_text("---\ndescription: n\n---\n\nNew.\n")
    await watch.check()
    again = _Owners()
    await UncommittedEditsWatch(w.store, again, tmp_path / "data" / "notice.json").check()
    assert len(owners.sent) == 1 and again.sent == []
