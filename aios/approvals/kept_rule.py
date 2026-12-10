from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall


class KeptRule(ApprovalRule):
    """A rule ai-os keeps itself (config changes, messages, webhooks, data access),
    evaluated before the tools set to `ask`: its refusal and its own question, with
    its own approver, always decide. Its yes is only "no objection", so a tool set
    to `ask` is still asked."""

    def __init__(self, rule: ApprovalRule) -> None:
        self._rule = rule

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        decision = self._rule.evaluate(call)
        if decision is None or decision.verdict is PolicyVerdict.ALLOW:
            return None
        return decision
