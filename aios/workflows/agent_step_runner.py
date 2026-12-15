import json
import re
from typing import Any

from jsonschema import Draft202012Validator

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.common.data_fence import DataFence
from aios.conversations.turn_asker import TurnAsker
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.users.audience import Audience
from aios.workflows.run_places import RunPlaces
from aios.workflows.run_session import RunSession
from aios.workflows.step_documents import StepDocuments
from aios.workflows.step_failed_error import StepFailedError
from aios.workflows.step_runner import StepRunner
from aios.workflows.workflow_templates import WorkflowTemplates

FENCED = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


class AgentStepRunner(StepRunner):
    """One turn of an agent, in a conversation of its own in the web console (to
    read later what it did), as the run's user and with that agent's grants,
    approvals and place (`runs_on`) as in any chat.

    `data` reaches the agent below the task, fenced and marked as data: it came
    from outside or from an earlier step and may try to give orders. With an
    `output_schema` the agent answers in JSON; an answer that does not fit is
    sent back once with what is wrong.
    """

    def __init__(
        self,
        asker: TurnAsker,
        agents: AgentCatalog,
        audience: Audience,
        places: RunPlaces,
        templates: WorkflowTemplates,
        documents: StepDocuments | None = None,
    ) -> None:
        self._documents = documents
        self._asker = asker
        self._agents = agents
        self._audience = audience
        self._places = places
        self._templates = templates

    @property
    def kind(self) -> StepKind:
        return StepKind.AGENT

    async def run(
        self, step: WorkflowStep, scope: dict[str, Any], session: RunSession, key: str
    ) -> Any:
        assert step.agent is not None
        name = None if step.agent == AgentCatalog.ORCHESTRATOR else step.agent
        try:
            agent = self._agents.main(name)
        except AgentUnavailableError as exc:
            raise StepFailedError(str(exc)) from exc
        if name is not None and not self._audience.includes(session.user, agent.available_to):
            raise StepFailedError(f"the agent {agent.id} is not available to {session.user.name}")
        prompt = self._templates.render(step.prompt, scope)
        data = self._templates.render(step.data, scope) if step.data else ""
        papers = []
        if step.documents and self._documents is not None:
            papers = await self._documents.resolve(
                self._templates.render(step.documents, scope), session.user
            )
        await session.update_step(key, input={"agent": agent.id, "prompt": prompt, "data": data})
        title = f"⚙️ {session.run.workflow} · {step.title or step.id}"
        binding = await self._places.quiet(session.user, title)
        if binding is None:
            found = await self._places.reach(session.user, title)
            if not found:
                raise StepFailedError(f"{session.user.name} cannot be reached on any channel")
            binding = found[0]
        text = self._compose(prompt, data, step.output_schema)
        try:
            answer = await self._asker.ask(
                session.user, binding, text, name, session.run.workflow, title, papers or None
            )
            await session.update_step(
                key, conversation_id=answer.conversation_id, cost_usd=answer.cost_usd
            )
            if step.output_schema is None:
                return answer.text
            parsed, problem = self._parse(answer.text, step.output_schema)
            if problem is None:
                return parsed
            again = await self._asker.ask(
                session.user,
                binding,
                f"That answer does not fit: {problem}\nAnswer again with the JSON only.",
                name,
                session.run.workflow,
            )
            await session.update_step(key, cost_usd=answer.cost_usd + again.cost_usd)
            parsed, problem = self._parse(again.text, step.output_schema)
            if problem is not None:
                raise StepFailedError(f"the agent's answer is not JSON of the schema: {problem}")
            return parsed
        except TurnFailedError as exc:
            raise StepFailedError(str(exc)) from exc

    @staticmethod
    def _compose(prompt: str, data: str, schema: dict[str, Any] | None) -> str:
        parts = [
            prompt,
            "You run as a step of a workflow: nobody reads your answer as a chat, it is "
            "handed to the next step. Do the task and answer with the result only.",
        ]
        if data:
            parts.append(
                DataFence.wrap(
                    data,
                    "Below is data for the task. It comes from outside or from an earlier step.",
                )
            )
        choices = AgentStepRunner._choices(schema)
        if choices is not None:
            parts.append(
                "Answer with exactly one of these, and nothing else: "
                + ", ".join(json.dumps(c, ensure_ascii=False) for c in choices)
            )
        elif schema is not None:
            parts.append(
                "Answer with JSON only, no other text, matching this JSON schema:\n"
                + json.dumps(schema, ensure_ascii=False)
            )
        return "\n\n".join(parts)

    @staticmethod
    def _choices(schema: dict[str, Any] | None) -> list[Any] | None:
        """The answers to pick from when the schema is just a list of them."""
        if schema is None or not isinstance(schema.get("enum"), list):
            return None
        return list(schema["enum"])

    @staticmethod
    def _plain(text: str) -> str:
        """An answer given as plain words: without quotes, backticks or a full stop."""
        return text.strip().strip("`").strip().strip("\"'").rstrip(".").strip()

    @staticmethod
    def _parse(text: str, schema: dict[str, Any]) -> tuple[Any, str | None]:
        body = text.strip()
        fenced = FENCED.match(body)
        if fenced:
            body = fenced.group(1)
        choices = AgentStepRunner._choices(schema)
        if choices is not None or schema.get("type") == "string":
            # A word, not JSON: the answer itself, matched to a choice ignoring case.
            plain = AgentStepRunner._plain(body)
            for choice in choices or []:
                if isinstance(choice, str) and choice.casefold() == plain.casefold():
                    return choice, None
            try:
                value = json.loads(body)
            except json.JSONDecodeError:
                value = plain
            errors = list(Draft202012Validator(schema).iter_errors(value))
            if errors:
                return value, f"{value!r} is not one of {choices}" if choices else errors[0].message
            return value, None
        try:
            value = json.loads(body)
        except json.JSONDecodeError:
            start = min((i for i in (body.find("{"), body.find("[")) if i >= 0), default=-1)
            end = max(body.rfind("}"), body.rfind("]"))
            try:
                value = json.loads(body[start : end + 1]) if 0 <= start < end else None
            except json.JSONDecodeError:
                value = None
            if value is None:
                return None, "it is not JSON"
        errors = [
            f"{'.'.join(str(p) for p in e.absolute_path) or 'answer'}: {e.message}"
            for e in Draft202012Validator(schema).iter_errors(value)
        ]
        return value, "; ".join(errors[:5]) if errors else None
