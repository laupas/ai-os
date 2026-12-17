from dependency_injector import containers, providers

from aios.approvals.approval_service import ApprovalService
from aios.approvals.permission_settings import PermissionSettings


class ApprovalsContainer(containers.DeclarativeContainer):
    """The approval service, and which tools are asked for. The policy is in
    `ApprovalPolicyContainer`, because it takes rules from the tools, and one of the
    tools needs this service."""

    approvals = providers.Dependency()
    users = providers.Dependency()
    authorizer = providers.Dependency()
    presenters = providers.Dependency()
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

    permissions = providers.Singleton(
        PermissionSettings,
        config=permissions_config,
        agents=agents,
        collections=configurable_collections,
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
    )
