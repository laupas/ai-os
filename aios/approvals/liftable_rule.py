from aios.approvals.allow_rule_uses import AllowRuleUses
from aios.approvals.allow_rules import AllowRules
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.approvals.approval_call import ApprovalCall


class LiftableRule(ApprovalRule):
    """Wraps a rule whose question an approver may turn into "allow from now on":
    the configurable ones (a tool set to `ask`, a code connector's own question,
    Bash on a runner) and the kept rules whose category has an `allow` of its own
    (starting an agent, starting a workflow). Nothing else is wrapped, so a
    question ai-os always asks is never skipped and never offered.

    When a standing rule covers the question it says nothing (None), exactly like
    an `allow` setting: never ALLOW, so the rules after it still decide. When none
    does, the question carries the call, so its approver may make one. A refusal
    passes unchanged."""

    def __init__(self, rule: ApprovalRule, rules: AllowRules, uses: AllowRuleUses) -> None:
        self._rule = rule
        self._rules = rules
        self._uses = uses

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        decision = self._rule.evaluate(call)
        if decision is None or decision.verdict is not PolicyVerdict.ASK or not decision.liftable:
            return decision
        covering = self._rules.covering(call, decision)
        if covering is not None:
            self._uses.note(covering, call.tool_name, call.user.name)
            return None
        asked = ApprovalCall(tool_name=call.tool_name, tool_input=call.tool_input, agent=call.agent)
        return decision.model_copy(update={"call": asked})

    @classmethod
    def around(
        cls, rule: ApprovalRule, rules: AllowRules | None, uses: AllowRuleUses | None
    ) -> ApprovalRule:
        """`rule` wrapped, or as it is where no standing rules are kept (a test's
        container that builds only part of ai-os)."""
        if rules is None or uses is None:
            return rule
        return cls(rule, rules, uses)
