import json
import re
from typing import Any

from jinja2 import StrictUndefined, TemplateSyntaxError, UndefinedError
from jinja2.sandbox import SandboxedEnvironment, SecurityError

from aios.workflows.template_error import TemplateError

WHOLE = re.compile(r"^\s*\{\{(.*)\}\}\s*$", re.DOTALL)


class _DataFirstEnvironment(SandboxedEnvironment):
    """`a.items` is the key `items` of a mapping, not its method: workflow data is
    JSON, and its keys are what a template means."""

    def getattr(self, obj: Any, attribute: str) -> Any:
        if isinstance(obj, dict) and attribute in obj:
            return obj[attribute]
        return super().getattr(obj, attribute)


class WorkflowTemplates:
    """Fills in a workflow's templates and evaluates its expressions with Jinja, in
    its sandbox: a template reads the values it is given and calls nothing else.
    A name that is not there is an error, not an empty string, so a typo in
    `steps.extarct.output` fails the step instead of sending nothing.

    Values that are not text come out as JSON (`{{ steps.a.output }}` of a dict).
    """

    def __init__(self) -> None:
        self._env = _DataFirstEnvironment(
            undefined=StrictUndefined, autoescape=False, finalize=self._finalize
        )
        self._env.filters["json"] = lambda value: json.dumps(value, ensure_ascii=False)

    def render(self, text: str, scope: dict[str, Any]) -> str:
        if "{" not in text:
            return text
        try:
            return self._env.from_string(text).render(scope)
        except (TemplateSyntaxError, UndefinedError, SecurityError, TypeError) as exc:
            raise TemplateError(f"{text[:80]!r}: {exc}") from exc

    def evaluate(self, expression: str, scope: dict[str, Any]) -> Any:
        """An expression's value; `{{ ... }}` around it is allowed."""
        source = self._bare(expression)
        try:
            value = self._env.compile_expression(source, undefined_to_none=False)(scope)
        except (TemplateSyntaxError, UndefinedError, SecurityError, TypeError) as exc:
            raise TemplateError(f"{source[:80]!r}: {exc}") from exc
        if callable(value):
            raise TemplateError(f"{source[:80]!r} gives a function, not a value")
        return value

    def fill(self, value: Any, scope: dict[str, Any]) -> Any:
        """Fills in every string of a value. A string that is one `{{ ... }}`
        keeps the type of what it gives."""
        if isinstance(value, str):
            whole = WHOLE.match(value)
            if whole and "{{" not in whole.group(1):
                return self.evaluate(whole.group(1), scope)
            return self.render(value, scope)
        if isinstance(value, list):
            return [self.fill(v, scope) for v in value]
        if isinstance(value, dict):
            return {k: self.fill(v, scope) for k, v in value.items()}
        return value

    def problems(self, text: str, expression: bool = False) -> list[str]:
        """What keeps a template (or expression) from being read at all."""
        try:
            if expression:
                self._env.compile_expression(self._bare(text))
            else:
                self._env.parse(text)
        except TemplateSyntaxError as exc:
            return [f"{text[:80]!r}: {exc.message}"]
        return []

    @staticmethod
    def _bare(expression: str) -> str:
        whole = WHOLE.match(expression)
        return whole.group(1).strip() if whole else expression.strip()

    @staticmethod
    def _finalize(value: Any) -> Any:
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return value
