import pytest

from aios.config_repo.branch_error import BranchError
from aios.config_repo.config_branches import ConfigBranches
from aios.entities.agents.agent import Agent
from tests.config_repo.repo_world import RepoWorld

HAND = "---\ndescription: By hand.\n---\n\nNot committed.\n"
WEATHER = Agent(id="weather", description="Weather.", prompt="Say the weather.\n")


async def _world(tmp_path):  # type: ignore[no-untyped-def]
    w = RepoWorld(tmp_path)
    w.repo.init()
    await w.agents.put(WEATHER)
    return w, ConfigBranches(w.store, w.collections)


async def test_the_overview_works_before_the_first_commit(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    w.repo.init()
    overview = await ConfigBranches(w.store, w.collections).overview()
    assert overview["current"] == "main"
    assert overview["branches"] == []


async def test_a_branch_is_a_version_ai_os_switches_to_and_back(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    await branches.switch("experiment")
    await w.agents.put(WEATHER.model_copy(update={"prompt": "Say it in German.\n"}))
    overview = await branches.overview()
    assert overview["current"] == "experiment"
    assert {b["name"]: b["current"] for b in overview["branches"]} == {
        "experiment": True,
        "main": False,
    }
    await branches.switch("main")
    assert w.agents.get("weather").prompt == "Say the weather.\n"  # type: ignore[union-attr]
    main = next(b for b in (await branches.overview())["branches"] if b["name"] == "experiment")
    assert (main["ahead"], main["behind"]) == (1, 0)
    assert (await branches.compare("experiment"))["files"] == [
        {"status": "M", "path": "agents/weather.md"}
    ]


async def test_a_merge_into_another_branch_leaves_the_running_one_alone(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    await branches.create("staging", None)
    await branches.switch("experiment")
    await w.agents.put(WEATHER.model_copy(update={"prompt": "Say it in German.\n"}))
    await branches.switch("main")
    assert await branches.merge("experiment", "staging") == []  # in a worktree
    assert w.agents.get("weather").prompt == "Say the weather.\n"  # type: ignore[union-attr]
    assert await branches.merge("experiment", "main") == []  # the running branch: reloaded
    assert w.agents.get("weather").prompt == "Say it in German.\n"  # type: ignore[union-attr]
    assert w.repo.is_clean()


async def test_a_conflicting_merge_is_undone_and_names_its_files(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    await w.agents.put(WEATHER.model_copy(update={"prompt": "On main.\n"}))
    await branches.switch("experiment")
    await w.agents.put(WEATHER.model_copy(update={"prompt": "On the branch.\n"}))
    await branches.switch("main")
    assert await branches.merge("experiment", "main") == ["agents/weather.md"]
    assert w.repo.is_clean() and w.agents.get("weather").prompt == "On main.\n"  # type: ignore[union-attr]


async def test_main_and_the_running_branch_are_kept_and_names_are_checked(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("feature/x", None)
    with pytest.raises(BranchError):
        await branches.delete("main", False)
    await branches.switch("feature/x")
    with pytest.raises(BranchError):
        await branches.delete("feature/x", False)
    await w.agents.put(WEATHER.model_copy(update={"prompt": "Unmerged.\n"}))
    await branches.switch("main")
    with pytest.raises(BranchError):
        await branches.delete("feature/x", False)  # unmerged work
    await branches.delete("feature/x", True)
    for bad in ("../x", "a b", "-x", "x.lock"):
        with pytest.raises(BranchError):
            await branches.create(bad, None)


async def test_switching_is_refused_over_uncommitted_edits(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    (w.root / "agents" / "weather.md").write_text("edited by hand, not committed\n")
    with pytest.raises(BranchError):
        await branches.switch("experiment")


async def test_uncommitted_edits_are_listed_and_a_switch_commits_or_discards_them(
    tmp_path,
) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    (w.root / "agents" / "weather.md").write_text(HAND)
    (w.root / "notes.txt").write_text("stray\n")
    overview = await branches.overview()
    assert not overview["clean"]
    assert overview["uncommitted"] == [
        {"status": "M", "path": "agents/weather.md"},
        {"status": "?", "path": "notes.txt"},
    ]
    await branches.switch("experiment", "commit")  # onto main, then switch
    assert w.repo.is_clean() and w.repo.current_branch() == "experiment"
    assert w.repo.show("main", "notes.txt") == "stray\n"
    (w.root / "agents" / "weather.md").write_text(HAND)
    await branches.switch("main", "discard")
    assert w.repo.is_clean() and w.repo.show("experiment", "notes.txt") is None
    (w.root / "agents" / "weather.md").write_text(HAND.replace("Not", "Never"))
    await branches.settle("discard")  # back to what the commit above put on main
    assert w.repo.is_clean() and w.agents.get("weather").prompt == "Not committed.\n"  # type: ignore[union-attr]


async def test_a_branch_is_reset_to_another_and_the_running_one_reloads(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("experiment", None)
    await w.agents.put(WEATHER.model_copy(update={"prompt": "Only on main.\n"}))
    await branches.reset("experiment", "main")  # not running: just moved
    assert w.repo.ahead_behind("experiment", "main") == (0, 0)
    await branches.create("old", None)
    await branches.reset("old", "main")
    await branches.switch("old")
    await w.agents.put(WEATHER.model_copy(update={"prompt": "Only on old.\n"}))
    (w.root / "stray.txt").write_text("x\n")
    await branches.reset("old", "main")  # running: commit and edits dropped, reloaded
    assert w.repo.is_clean() and w.agents.get("weather").prompt == "Only on main.\n"  # type: ignore[union-attr]
    for bad in ("old", "nope", "origin/main"):  # itself, unknown, never fetched
        with pytest.raises(BranchError):
            await branches.reset("old", bad)


async def test_uncommitted_edits_go_along_to_another_branch_unless_it_differs(tmp_path) -> None:
    w, branches = await _world(tmp_path)
    await branches.create("dev", None)
    (w.root / "agents" / "weather.md").write_text(HAND)
    (w.root / "notes.txt").write_text("stray\n")
    await branches.switch("dev", "carry")
    assert w.repo.current_branch() == "dev"
    assert {e["path"] for e in w.repo.uncommitted()} == {"agents/weather.md", "notes.txt"}
    # Carried, still uncommitted: they wait, the running agent is the committed one.
    assert w.agents.get("weather").prompt != "Not committed.\n"  # type: ignore[union-attr]
    await branches.settle("commit")  # on dev
    assert w.agents.get("weather").prompt == "Not committed.\n"  # type: ignore[union-attr]
    await branches.switch("main")
    (w.root / "agents" / "weather.md").write_text(HAND.replace("Not", "Never"))
    with pytest.raises(BranchError):
        await branches.switch("dev", "carry")  # dev has its own version of it
    assert w.repo.current_branch() == "main" and not w.repo.is_clean()
