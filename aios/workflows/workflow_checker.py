from typing import Any

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.webhooks.webhook_destination import WebhookDestination
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.workflows.workflow_templates import WorkflowTemplates


class WorkflowChecker:
    """What is wrong with a workflow beyond its shape (which `Workflow` checks): the
    agents, destinations and workflows it names exist, and its templates and
    expressions can be read. Checked on every save, so a typo is found then and
    not in a run at 3 a.m."""

    def __init__(
        self,
        agents: AgentCatalog,
        webhooks: Collection[WebhookDestination],
        workflows: Collection[Workflow],
        templates: WorkflowTemplates,
    ) -> None:
        self._agents = agents
        self._webhooks = webhooks
        self._workflows = workflows
        self._templates = templates

    def problems(self, workflow: Workflow) -> list[str]:
        found: list[str] = []
        if workflow.output:
            found += self._templates.problems(workflow.output)
        for step in workflow.walk():
            where = f"step {step.id}"
            if step.kind is StepKind.AGENT:
                agent = self._agents.get(step.agent or "")
                if agent is None or not agent.enabled:
                    found.append(f"{where}: no agent called {step.agent!r} is on")
                found += self._texts(where, [step.prompt, step.data])
            elif step.kind is StepKind.WEBHOOK:
                if self._webhooks.get(step.webhook or "") is None:
                    found.append(f"{where}: no webhook destination called {step.webhook!r}")
                found += self._texts(where, list(self._strings(step.fields)))
            elif step.kind is StepKind.SEND_MESSAGE and step.send_message is not None:
                spec = step.send_message
                found += self._texts(where, [spec.to, spec.text, spec.subject or ""])
            elif step.kind is StepKind.APPROVE:
                found += self._texts(where, [step.approve or "", *step.options])
            elif step.kind is StepKind.IF:
                found += [
                    f"{where}: {p}" for p in self._templates.problems(step.condition or "", True)
                ]
            elif step.kind is StepKind.FOREACH:
                found += [
                    f"{where}: {p}" for p in self._templates.problems(step.foreach or "", True)
                ]
            elif step.kind is StepKind.WORKFLOW:
                if (
                    step.workflow != workflow.id
                    and self._workflows.get(step.workflow or "") is None
                ):
                    found.append(f"{where}: no workflow called {step.workflow!r}")
                found += self._texts(where, list(self._strings(step.inputs)))
        return found

    def _texts(self, where: str, texts: list[str]) -> list[str]:
        return [f"{where}: {p}" for t in texts if t for p in self._templates.problems(t)]

    @classmethod
    def _strings(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            return [value]
        if isinstance(value, list):
            return [s for v in value for s in cls._strings(v)]
        if isinstance(value, dict):
            return [s for v in value.values() for s in cls._strings(v)]
        return []
