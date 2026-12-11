import re
from typing import Any

from pydantic import ValidationError

from aios.web.workflow_issue import WorkflowIssue

STEP_PREFIX = re.compile(r"^step (\w+): (.*)$", re.DOTALL)
FRIENDLY = {
    "String should have at least 1 character": "is empty",
    "Field required": "is missing",
    "Extra inputs are not permitted": "is not a field of this step",
    "Input should be a valid string": "should be text",
    "Input should be a valid dictionary": "should be a mapping",
    "List should have at least 1 item after validation, not 0": "needs at least one step",
}


class WorkflowIssues:
    """Turns what `Workflow` and `WorkflowChecker` find into issues per step: a
    validation error's location in the raw document leads to the step it is in."""

    @classmethod
    def of_validation(cls, error: ValidationError, data: dict[str, Any]) -> list[WorkflowIssue]:
        issues = []
        for e in error.errors():
            loc = list(e["loc"])
            step, rest = cls._step_at(data, loc)
            message = str(e["msg"]).removeprefix("Value error, ")
            message = FRIENDLY.get(message, message)
            stated = STEP_PREFIX.match(message)
            if stated:
                step, message = stated.group(1), stated.group(2)
                rest = []
            field = ".".join(str(p) for p in rest)
            issues.append(
                WorkflowIssue(step=step, message=f"{field} {message}" if field else message)
            )
        return issues

    @staticmethod
    def of_problems(problems: list[str]) -> list[WorkflowIssue]:
        issues = []
        for problem in problems:
            stated = STEP_PREFIX.match(problem)
            if stated:
                issues.append(WorkflowIssue(step=stated.group(1), message=stated.group(2)))
            else:
                issues.append(WorkflowIssue(message=problem))
        return issues

    @staticmethod
    def _step_at(data: Any, loc: list[Any]) -> tuple[str | None, list[Any]]:
        """The innermost step `loc` leads into, and what is left of it there."""
        step: str | None = None
        rest = loc
        node = data
        for i, part in enumerate(loc):
            try:
                node = node[part]
            except (KeyError, IndexError, TypeError):
                break
            if (
                isinstance(part, int)
                and i > 0
                and loc[i - 1] in ("steps", "then", "else", "do")
                and isinstance(node, dict)
            ):
                step = str(node.get("id") or f"#{part + 1}")
                rest = loc[i + 1 :]
        return step, rest
