from aios.entities.conversations.conversation import Conversation
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.goals.goal_place import GoalPlace
from aios.storage.collection import Collection


class GoalLinks:
    """What a conversation belongs to, for a goal's log: the trigger whose run it is
    and the workflow run it is the conversation or an agent step of.

    A quiet run's hidden conversation is named by its trigger only: it is deleted
    when the run stays quiet, so a link to it would lead nowhere."""

    def __init__(
        self,
        conversations: Collection[Conversation],
        workflow_runs: Collection[WorkflowRun] | None = None,
    ) -> None:
        self._conversations = conversations
        self._workflow_runs = workflow_runs

    def of(self, conversation_id: str | None) -> GoalPlace:
        if conversation_id is None:
            return GoalPlace()
        conversation = self._conversations.get(conversation_id)
        if conversation is not None and conversation.hidden:
            return GoalPlace(trigger_id=conversation.trigger_id)
        run = self._workflow_run(conversation_id)
        return GoalPlace(
            conversation_id=conversation_id,
            trigger_id=conversation.trigger_id if conversation is not None else None,
            workflow_run_id=run.id if run is not None else None,
            workflow=run.workflow if run is not None else None,
        )

    def _workflow_run(self, conversation_id: str) -> WorkflowRun | None:
        if self._workflow_runs is None:
            return None
        return self._workflow_runs.find(
            lambda r: (
                r.conversation_id == conversation_id
                or any(s.conversation_id == conversation_id for s in r.steps.values())
            )
        )
