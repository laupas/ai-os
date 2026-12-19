from aios.store.store_merge import StoreMerge
from aios.store.text_merge import TextMerge

BASE = {
    "id": "a",
    "description": "Old.",
    "prompt": "One.\nTwo.\nThree.\nFour.\nFive.\n",
    "model": None,
}


def _merge(local: dict, new: dict, kept: frozenset[str] = frozenset()):  # type: ignore[no-untyped-def]
    return StoreMerge(TextMerge()).merge(BASE, {**BASE, **local}, {**BASE, **new}, kept)


def test_a_field_only_one_side_changed_takes_that_side() -> None:
    result = _merge({"model": "haiku"}, {"description": "New."})
    assert result.conflicts == []
    assert (result.document["model"], result.document["description"]) == ("haiku", "New.")


def test_text_both_changed_is_merged_line_by_line() -> None:
    result = _merge(
        {"prompt": "One, here.\nTwo.\nThree.\nFour.\nFive.\n"},
        {"prompt": "One.\nTwo.\nThree.\nFour.\nFive, there.\n"},
    )
    assert result.conflicts == []
    assert result.document["prompt"] == "One, here.\nTwo.\nThree.\nFour.\nFive, there.\n"


def test_the_same_lines_changed_differently_is_a_conflict_and_keeps_the_local_text() -> None:
    mine = "One.\nTwo.\nThree, here.\nFour.\nFive.\n"
    result = _merge({"prompt": mine}, {"prompt": "One.\nTwo.\nThree, there.\nFour.\nFive.\n"})
    assert result.conflicts == ["prompt"]
    assert result.document["prompt"] == mine


def test_both_changing_a_value_alike_is_no_conflict_and_none_is_a_value() -> None:
    assert _merge({"model": "haiku"}, {"model": "haiku"}).conflicts == []
    result = _merge({"model": "haiku"}, {"model": "sonnet"})
    assert result.conflicts == ["model"] and result.document["model"] == "haiku"
    assert _merge({}, {}).document["model"] is None


def test_kept_fields_are_always_the_local_ones() -> None:
    result = _merge({"model": "haiku"}, {"model": "sonnet"}, kept=frozenset({"model"}))
    assert result.conflicts == [] and result.document["model"] == "haiku"


def test_a_field_one_side_removed_or_added() -> None:
    added = StoreMerge(TextMerge()).merge(BASE, BASE, {**BASE, "skills": ["x"]})
    assert added.document["skills"] == ["x"]
    removed = StoreMerge(TextMerge()).merge(
        BASE, {k: v for k, v in BASE.items() if k != "model"}, BASE
    )
    assert "model" not in removed.document


def test_lists_of_names_both_changed_merge_as_sets_keeping_the_local_order() -> None:
    base = {**BASE, "skills": ["a", "b"]}
    result = StoreMerge(TextMerge()).merge(
        base, {**base, "skills": ["b", "a", "mine"]}, {**base, "skills": ["a", "theirs"]}
    )
    assert result.conflicts == []
    assert result.document["skills"] == ["a", "mine", "theirs"]  # b taken out by the source


def test_connectors_both_changed_merge_per_connector_and_tool() -> None:
    base = {**BASE, "connectors": {"aios": ["ask_human", "send_message"]}}
    mine = {**base, "connectors": {"aios": ["send_message", "ask_human", "x"], "gmail": ["*"]}}
    new = {**base, "connectors": {"aios": ["ask_human", "send_message", "goal_get"]}}
    result = StoreMerge(TextMerge()).merge(base, mine, new)
    assert result.conflicts == []
    assert result.document["connectors"] == {
        "aios": ["send_message", "ask_human", "x", "goal_get"],
        "gmail": ["*"],
    }


def test_a_mapping_whose_values_clash_is_a_conflict() -> None:
    base = {**BASE, "permissions": {"data:users": "read"}}
    result = StoreMerge(TextMerge()).merge(
        base,
        {**base, "permissions": {"data:users": "write"}},
        {**base, "permissions": {"data:users": "none"}},
    )
    assert result.conflicts == ["permissions"]
    assert result.document["permissions"] == {"data:users": "write"}
