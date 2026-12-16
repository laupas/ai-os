import yaml

from aios.config_repo.current_author import AIOS
from aios.triggers.trigger_name import TriggerName
from aios.triggers.trigger_names_migration import TriggerNamesMigration
from tests.config_repo.repo_world import RepoWorld


def _trigger(name: str) -> str:
    return f"name: {name}\nprompt: brief me\ncron:\n- 0 7 * * *\nuser_id: alice\n"


def _older_repository(w: RepoWorld, files: dict[str, str]) -> None:
    w.repo.init()
    (w.root / "triggers").mkdir()
    for doc_id, text in files.items():
        (w.root / "triggers" / f"{doc_id}.yaml").write_text(text)
    w.repo.commit(["triggers"], "before", AIOS)


async def test_each_trigger_moves_to_a_file_named_after_it_in_one_commit(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(
        w,
        {
            "0a1b2c3d4e5f6a7b": _trigger("Morning brief"),
            "1a1b2c3d4e5f6a7b": _trigger("morning-brief"),  # the same name: made unique
            "2a1b2c3d4e5f6a7b": _trigger("???"),
        },
    )
    await w.legacy.put(
        "triggers-state",
        "0a1b2c3d4e5f6a7b",
        {"id": "0a1b2c3d4e5f6a7b", "last_fired_at": "2026-12-01T07:00:00Z"},
    )
    head = w.repo.head()

    await TriggerNamesMigration(w.store, w.triggers).run()

    files = sorted(p.name for p in (w.root / "triggers").iterdir())
    assert files == ["morning-brief-2.yaml", "morning-brief.yaml", "trigger.yaml"]
    assert w.repo.is_clean() and len(w.repo.log("triggers")) == 2  # "before" and one more
    assert w.repo.head() != head
    moved = w.triggers.get("morning-brief")
    assert moved is not None and moved.aliases == ["0a1b2c3d4e5f6a7b"]
    assert moved.last_fired_at is not None  # carried with it
    assert await w.legacy.get("triggers-state", "0a1b2c3d4e5f6a7b") is None
    text = yaml.safe_load((w.root / "triggers" / "morning-brief.yaml").read_text())
    assert "name" not in text and text["prompt"] == "brief me"
    assert w.triggers.get("morning-brief-2").aliases == ["1a1b2c3d4e5f6a7b"]  # type: ignore[union-attr]


async def test_a_file_already_named_after_its_trigger_only_loses_the_name(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(w, {"brief": _trigger("brief")})

    await TriggerNamesMigration(w.store, w.triggers).run()

    trigger = w.triggers.get("brief")
    assert trigger is not None and trigger.aliases == []
    assert "name" not in yaml.safe_load((w.root / "triggers" / "brief.yaml").read_text())


async def test_running_it_again_changes_nothing(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    _older_repository(w, {"0a1b2c3d4e5f6a7b": _trigger("brief")})
    await TriggerNamesMigration(w.store, w.triggers).run()
    head = w.repo.head()

    await TriggerNamesMigration(w.store, w.triggers).run()

    assert w.repo.head() == head


async def test_a_moved_name_does_not_take_one_a_trigger_has_already(tmp_path) -> None:
    w = RepoWorld(tmp_path)
    taken = _trigger("brief").replace("name: brief\n", "")
    _older_repository(w, {"brief": taken, "0a1b2c3d4e5f6a7b": _trigger("Brief")})

    await TriggerNamesMigration(w.store, w.triggers).run()

    assert w.triggers.get("brief").aliases == []  # type: ignore[union-attr]
    assert w.triggers.get("brief-2").aliases == ["0a1b2c3d4e5f6a7b"]  # type: ignore[union-attr]


def test_a_name_is_made_from_any_text() -> None:
    assert TriggerName.of("ai os marketing trigger") == "ai-os-marketing-trigger"
    assert TriggerName.of("  Zürich: 07:00!  ") == "z-rich-07-00"
    assert TriggerName.of("") == "trigger"
    assert len(TriggerName.of("x" * 100)) == 64
    assert TriggerName.unused("a", {"a", "a-2"}) == "a-3"
    assert TriggerName.valid("a-1") and not TriggerName.valid("-a") and not TriggerName.valid("A")
