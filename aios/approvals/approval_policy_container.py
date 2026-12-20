from dependency_injector import containers, providers

from aios.approvals.deny_list_rule import DenyListRule
from aios.approvals.file_access_rule import FileAccessRule
from aios.approvals.file_root_guard import FileRootGuard
from aios.approvals.host_access_rule import HostAccessRule
from aios.approvals.kept_rule import KeptRule
from aios.approvals.known_tools_rule import KnownToolsRule
from aios.approvals.liftable_rule import LiftableRule
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_approval_rule import ToolApprovalRule


class ApprovalPolicyContainer(containers.DeclarativeContainer):
    """Guards that decide before anything else first (a memory consolidation pass
    uses no tool at all), then general rules (unknown or denied tools refused, files
    kept in their folders), then the agent's grants and the code connectors' own approvals, then
    the rules other domains contribute and ai-os keeps itself, then the tools set to
    `ask`. A kept rule's refusal or question decides before an `ask` setting could
    put the call to any approver (`KeptRule`); its yes still leaves the `ask`. A
    turn on a runner is held to its host scope after its grants, before the other
    questions.

    The grants come before any question, so a tool an agent was not granted is
    refused rather than put to a human.

    The questions an approver may turn into "allow from now on" are wrapped in
    `LiftableRule`: the tools set to `ask` and Bash on a runner here, a code
    connector's own question and the start of an agent or a workflow where they
    are made. The singletons are shared with the MCP server's and the workflows'
    policies, so a standing rule decides the same everywhere."""

    tool_approvals = providers.Dependency()
    files_config = providers.Dependency()  # a getter: aios.yaml as it is now
    builtin_tools = providers.Dependency()
    tool_prefixes = providers.Dependency()
    guard_rules = providers.Dependency(default=[])
    grant_rules = providers.Dependency(default=[])
    extra_rules = providers.Dependency(default=[])
    protected_dirs = providers.Dependency(default=[])
    allow_rules = providers.Dependency(default=providers.Object(None))
    allow_rule_uses = providers.Dependency(default=providers.Object(None))

    known_tools_rule = providers.Singleton(
        KnownToolsRule, builtin_tools=builtin_tools, tool_prefixes=tool_prefixes
    )
    deny_list_rule = providers.Singleton(DenyListRule, approvals=tool_approvals)
    file_root_guard = providers.Singleton(FileRootGuard, protected=protected_dirs)
    file_access_rule = providers.Singleton(
        FileAccessRule, config=files_config, guard=file_root_guard
    )
    tool_approval_rule = providers.Singleton(
        LiftableRule.around,
        rule=providers.Singleton(ToolApprovalRule, approvals=tool_approvals),
        rules=allow_rules,
        uses=allow_rule_uses,
    )
    host_access_rule = providers.Singleton(
        LiftableRule.around,
        rule=providers.Singleton(HostAccessRule, approvals=tool_approvals),
        rules=allow_rules,
        uses=allow_rule_uses,
    )
    policy = providers.Singleton(
        RuleBasedApprovalPolicy,
        rules=providers.Callable(
            lambda guards, known, deny, files, grants, host, ask, extra: [
                *guards,
                known,
                deny,
                files,
                *grants,
                host,
                *(KeptRule(rule) for rule in extra),
                ask,
            ],
            guard_rules,
            known_tools_rule,
            deny_list_rule,
            file_access_rule,
            grant_rules,
            host_access_rule,
            tool_approval_rule,
            extra_rules,
        ),
    )
