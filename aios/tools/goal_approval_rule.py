from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.conversations.conversation import Conversation
from aios.entities.goals.goal_state import GoalState
from aios.goals.goal_approver_check import GOALS
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.goals.goal_owner_verdict import GoalOwnerVerdict
from aios.storage.collection import Collection
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.goal_create_tool import GoalCreateTool
from aios.tools.goal_update_tool import GoalUpdateTool


class GoalApprovalRule(ApprovalRule):
    """An agent proposes a goal, a person confirms it; decided here, never by the
    prompt.

    - `goal_create` is always asked. A goal for the turn's user or one of their
      teams, or for people who may be messaged unasked, is asked of the turn's user
      themselves ("keep track of this?"). One for anybody else is asked of an
      approver, as a message to them would be (`GoalOwnerCheck`); nobody by that
      name is refused.
    - `goal_update` ending a goal (done, dropped) is asked of the turn's user.
    - In a quiet run's hidden conversation nobody would see a question: creating
      and ending are refused there, and the agent reports instead.

    Everything else is left to the tools, which check `GoalAccess` themselves.
    """

    CREATE = AiosToolServer.TOOL_PREFIX + GoalCreateTool.NAME
    UPDATE = AiosToolServer.TOOL_PREFIX + GoalUpdateTool.NAME

    def __init__(self, owners: GoalOwnerCheck, conversations: Collection[Conversation]) -> None:
        self._owners = owners
        self._conversations = conversations

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name == self.CREATE:
            return self._create(call)
        if call.tool_name == self.UPDATE:
            return self._update(call)
        return None

    def _create(self, call: ToolCall) -> PolicyDecision:
        if self._hidden(call):
            return PolicyDecision.deny(
                "Nobody sees a question in this run. Suggest the goal in your reply instead."
            )
        title = str(call.tool_input.get("title", "")).strip()
        owner = self._owners.decide(call.user, call.tool_input.get("owner"))
        if owner.verdict is GoalOwnerVerdict.REFUSED:
            return PolicyDecision.deny(owner.reason)
        fields = [
            PreviewField(label="Goal", value=title),
            PreviewField(label="For", value=owner.label),
        ]
        if call.tool_input.get("due_on"):
            fields.append(PreviewField(label="Due", value=str(call.tool_input["due_on"])))
        done_when = str(call.tool_input.get("done_when") or "")
        preview = ApprovalPreview(
            title="Keep track of this goal?",
            fields=fields,
            sections=[ToolInputPreview.section(done_when, "Done when")] if done_when else [],
        )
        if owner.verdict is GoalOwnerVerdict.ASK:
            return PolicyDecision.ask_about(preview)
        return PolicyDecision.ask_about(preview, change=self._asking(call, title))

    def _update(self, call: ToolCall) -> PolicyDecision | None:
        state = call.tool_input.get("state")
        if state not in (GoalState.DONE.value, GoalState.DROPPED.value):
            return None
        if self._hidden(call):
            return PolicyDecision.deny(
                "Nobody sees a question in this run. Say in your reply that the goal can "
                "be ended, and the user ends it."
            )
        goal = str(call.tool_input.get("id", ""))
        preview = ApprovalPreview(
            title=f"Mark this goal {state}?",
            fields=[PreviewField(label="Goal", value=goal)],
            sections=[ToolInputPreview.section(str(call.tool_input["note"]), "Note")]
            if call.tool_input.get("note")
            else [],
        )
        return PolicyDecision.ask_about(preview, change=self._asking(call, goal))

    @staticmethod
    def _asking(call: ToolCall, name: str) -> ApprovalChange:
        """Marks the question as the turn's user's own to answer."""
        return ApprovalChange(
            kind=GOALS, name=name or "goal", action="save", document={"asked_of": call.user.id}
        )

    def _hidden(self, call: ToolCall) -> bool:
        conversation = self._conversations.get(call.conversation_id)
        return conversation is not None and conversation.hidden
