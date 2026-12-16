import json
import re

from pydantic import ValidationError

from aios.consolidation.consolidation_plan import ConsolidationPlan
from aios.consolidation.consolidation_plan_error import ConsolidationPlanError

MAX_CHANGES = 30
"""More proposals than this in one pass are not read: a pass that wants to change
that much is better looked at by a person, a few at a time."""

FENCED = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


class ConsolidationPlanParser:
    """Reads the plan out of the agent's answer: the last fenced JSON block, or else
    the outermost braces. Entries that do not fit the shape are left out one by one,
    so one bad entry does not lose the rest."""

    def parse(self, answer: str) -> ConsolidationPlan:
        data = self._json(answer)
        if not isinstance(data, dict):
            raise ConsolidationPlanError("the answer is not a JSON object")
        kept: dict[str, list] = {"add": [], "merge": [], "remove": []}
        count = 0
        for key in kept:
            entries = data.get(key) or []
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if count >= MAX_CHANGES:
                    break
                try:
                    probe = ConsolidationPlan.model_validate({key: [entry]})
                except ValidationError:
                    continue
                kept[key].extend(getattr(probe, key))
                count += 1
        return ConsolidationPlan(**kept)

    def _json(self, answer: str) -> object:
        candidates = [m.group(1) for m in FENCED.finditer(answer)][::-1]
        start, end = answer.find("{"), answer.rfind("}")
        if start != -1 and end > start:
            candidates.append(answer[start : end + 1])
        for candidate in candidates:
            try:
                return json.loads(candidate)
            except ValueError:
                continue
        raise ConsolidationPlanError("the answer holds no JSON plan")
