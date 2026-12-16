import pytest

from aios.consolidation.consolidation_plan_error import ConsolidationPlanError
from aios.consolidation.consolidation_plan_parser import ConsolidationPlanParser

PARSER = ConsolidationPlanParser()


def test_the_last_json_block_is_the_plan() -> None:
    answer = (
        'Draft:\n```json\n{"add": []}\n```\nFinal:\n```json\n'
        '{"add": [{"kind": "person", "subject": "Anna", "text": "Anna is the CFO"}],'
        ' "remove": [{"id": "m1"}]}\n```'
    )
    plan = PARSER.parse(answer)
    assert [a.subject for a in plan.add] == ["Anna"]
    assert [r.id for r in plan.remove] == ["m1"]


def test_a_bad_entry_is_left_out_and_the_rest_kept() -> None:
    plan = PARSER.parse(
        '{"add": [{"text": ""}, {"text": "Likes tea"}], "merge": [{"ids": [], "text": "x"}]}'
    )
    assert [a.text for a in plan.add] == ["Likes tea"]
    assert plan.merge == []


def test_an_answer_without_a_plan_is_an_error() -> None:
    with pytest.raises(ConsolidationPlanError):
        PARSER.parse("I could not find anything.")


def test_a_plan_is_cut_at_thirty_changes() -> None:
    entries = ",".join(f'{{"text": "fact {i}"}}' for i in range(50))
    assert PARSER.parse(f'{{"add": [{entries}]}}').size == 30
