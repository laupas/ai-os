"""A branch that HEAD names but that has no commit (a switch that stopped half-way,
seen on a server on 2026-11-30): nothing could be committed or pushed, and the first
commit that went through started a history of its own holding one file."""

import subprocess
from pathlib import Path

from aios.channels.owner_notice import OwnerNotice
from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.uncommitted_edits_watch import UncommittedEditsWatch
from aios.entities.agents.agent import Agent
from tests.config_repo.repo_world import RepoWorld

AUTHOR = ChangeAuthor(name="Alice", email="alice@example.com")
WEATHER = Agent(id="weather", description="Weather.", prompt="Say the weather.\n")
NEWS = Agent(id="news", description="News.", prompt="Say the news.\n")


class _Owners(OwnerNotice):
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def send(self, text: str) -> None:
        self.sent.append(text)


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


async def _half_switched(tmp_path: Path) -> tuple[RepoWorld, str]:
    """A repository whose remote has `dev` with weather and news, and whose HEAD
    names `dev` although no local `dev` exists; the files on disk are the remote's,
    weather edited. Returns the world and the remote's `dev` commit."""
    w = RepoWorld(tmp_path)
    w.repo.init()
    await w.agents.put(WEATHER)
    await w.agents.put(NEWS)
    git(w.root, "branch", "dev")
    remote = tmp_path / "remote.git"
    git(tmp_path, "clone", "--quiet", "--bare", str(w.root), str(remote))
    git(w.root, "remote", "add", "origin", str(remote))
    git(w.root, "fetch", "--quiet", "origin")
    git(w.root, "symbolic-ref", "HEAD", "refs/heads/dev")
    git(w.root, "update-ref", "-d", "refs/heads/dev")
    (w.root / "agents" / "weather.md").write_text(
        (w.root / "agents" / "weather.md").read_text().replace("Say the weather.", "Say it.")
    )
    assert w.repo.head() is None
    return w, git(w.root, "rev-parse", "origin/dev")


async def test_a_commit_continues_the_remote_branch(tmp_path) -> None:
    w, remote = await _half_switched(tmp_path)
    head = w.repo.commit(["agents/weather.md"], "agents/weather: update", AUTHOR)
    assert head is not None
    assert git(w.root, "rev-parse", "HEAD^") == remote
    assert git(w.root, "show", "--name-only", "--format=", "HEAD") == "agents/weather.md"
    assert w.repo.is_clean()


async def test_the_watch_sets_the_branch_and_tells_the_owners(tmp_path) -> None:
    w, remote = await _half_switched(tmp_path)
    owners = _Owners()
    await UncommittedEditsWatch(w.store, owners, tmp_path / "data" / "notice.json").check()
    assert w.repo.head() == remote
    assert "had no commit" in owners.sent[0] and remote[:8] in owners.sent[0]
    # Only the real edit is left, and the file on disk is untouched.
    assert w.repo.uncommitted() == [{"status": "M", "path": "agents/weather.md"}]
    assert "Say it." in (w.root / "agents" / "weather.md").read_text()
    await UncommittedEditsWatch(w.store, owners, tmp_path / "data" / "notice.json").check()
    assert sum("had no commit" in text for text in owners.sent) == 1


async def test_without_a_remote_branch_the_first_commit_takes_every_file(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    (w.root / "agents").mkdir()
    (w.root / "agents" / "weather.md").write_text("weather\n")
    (w.root / "agents" / "news.md").write_text("news\n")
    w.repo.commit(["agents/weather.md"], "agents/weather: add", AUTHOR)
    assert git(w.root, "ls-tree", "-r", "--name-only", "HEAD").split() == [
        "agents/news.md",
        "agents/weather.md",
    ]
    assert w.repo.is_clean()


async def test_a_switch_to_a_branch_only_the_remote_has_creates_it(tmp_path) -> None:
    w, remote = await _half_switched(tmp_path)
    w.repo.commit(["agents/weather.md"], "agents/weather: update", AUTHOR)
    git(w.root, "checkout", "--quiet", "-b", "other")
    git(w.root, "update-ref", "-d", "refs/heads/dev")
    w.repo.checkout("dev")
    assert w.repo.head() == remote
