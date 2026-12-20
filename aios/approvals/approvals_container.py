from dependency_injector import containers, providers

from aios.approvals.allow_rule_uses import AllowRuleUses
from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.allow_rules import AllowRules
from aios.approvals.approval_audit import ApprovalAudit
from aios.approvals.approval_batcher import ApprovalBatcher
from aios.approvals.approval_service import ApprovalService
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.permission_settings import PermissionSettings


class ApprovalsContainer(containers.DeclarativeContainer):
    """The approval service, and which tools are asked for. The policy is in
    `ApprovalPolicyContainer`, because it takes rules from the tools, and one of the
    tools needs this service.

    Who may answer is decided by one `ApproverJudge`, shared by the answers, the
    standing rules the policy consults ("allow from now on") and "approve all"."""

    approvals = providers.Dependency()
    users = providers.Dependency()
    authorizer = providers.Dependency()
    presenters = providers.Dependency()  # the channel directory
    clock = providers.Dependency()
    ids = providers.Dependency()
    approval_config = providers.Dependency()  # a getter: aios.yaml as it is now
    permissions_config = providers.Dependency()  # a getter: `permissions` as they are now
    configurable_collections = providers.Dependency()
    conversations = providers.Dependency()
    observers = providers.Dependency(default=[])
    listeners = providers.Dependency(default=[])
    # A getter of the `ApproverCheck`s, who else may answer: they are built later.
    checks = providers.Dependency(default=lambda: [])
    agents = providers.Dependency()
    allow_rule_store = providers.Dependency()  # the `approval-rules` collection
    batches = providers.Dependency()  # the `approval-batches` collection
    audit_trail = providers.Dependency()
    # The configuration repository's `batch`: one commit for what is written inside.
    commit = providers.Dependency()

    permissions = providers.Singleton(
        PermissionSettings,
        config=permissions_config,
        agents=agents,
        collections=configurable_collections,
    )

    judge = providers.Singleton(ApproverJudge, authorizer=authorizer, checks=checks, users=users)
    allow_rule_uses = providers.Singleton(AllowRuleUses, trail=audit_trail)
    allow_rules = providers.Singleton(
        AllowRules,
        rules=allow_rule_store,
        users=users,
        judge=judge,
        clock=clock,
        conversations=conversations,
    )
    allow_rule_writer = providers.Singleton(
        AllowRuleWriter,
        rules=allow_rule_store,
        commit=commit,
        judge=judge,
        trail=audit_trail,
        clock=clock,
        ids=ids,
        default_days=providers.Callable(lambda c: lambda: c().rule_days, approval_config),
        users=users,
    )

    service = providers.Singleton(
        ApprovalService,
        approvals=approvals,
        users=users,
        authorizer=authorizer,
        presenters=presenters,
        clock=clock,
        ids=ids,
        timeout_seconds=providers.Callable(lambda c: lambda: c().timeout_seconds, approval_config),
        conversations=conversations,
        observers=observers,
        listeners=listeners,
        checks=checks,
        judge=judge,
        audit=providers.Singleton(ApprovalAudit, trail=audit_trail, users=users),
        rules=allow_rule_writer,
        batcher=providers.Singleton(
            ApprovalBatcher,
            approvals=approvals,
            batches=batches,
            presenters=presenters,
            clock=clock,
            ids=ids,
        ),
        batches=batches,
    )
