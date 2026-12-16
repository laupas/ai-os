from dependency_injector import containers, providers

from aios.approvals.kept_rule import KeptRule
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.workflows.agent_step_runner import AgentStepRunner
from aios.workflows.approve_step_runner import ApproveStepRunner
from aios.workflows.message_step_runner import MessageStepRunner
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_factory import RunFactory
from aios.workflows.run_places import RunPlaces
from aios.workflows.step_documents import StepDocuments
from aios.workflows.step_tester import StepTester
from aios.workflows.webhook_step_runner import WebhookStepRunner
from aios.workflows.workflow_checker import WorkflowChecker
from aios.workflows.workflow_executor import WorkflowExecutor
from aios.workflows.workflow_runner import WorkflowRunner
from aios.workflows.workflow_templates import WorkflowTemplates
from aios.workflows.workflow_tool_caller import WorkflowToolCaller


class WorkflowsContainer(containers.DeclarativeContainer):
    """Workflows and their runs. A new kind of step is a `StepRunner` here and an
    entry in `runners` (and a key in `WorkflowStep`)."""

    workflows = providers.Dependency()
    runs = providers.Dependency()
    users = providers.Dependency()
    webhooks = providers.Dependency()
    agents = providers.Dependency()
    audience = providers.Dependency()
    authorizer = providers.Dependency()
    channels = providers.Dependency()
    resolver = providers.Dependency()
    recorder = providers.Dependency()
    delivery = providers.Dependency()
    approvals = providers.Dependency()
    asker = providers.Dependency()
    send_message = providers.Dependency()
    send_webhook = providers.Dependency()
    deny_list_rule = providers.Dependency()
    kept_rules = providers.Dependency()
    tool_approval_rule = providers.Dependency()
    ids = providers.Dependency()
    clock = providers.Dependency()
    config = providers.Dependency()  # a getter: `workflows` in aios.yaml as it is now
    icons = providers.Dependency()  # a getter: `icons` in aios.yaml as it is now
    artifacts = providers.Dependency(default=None)
    conversations = providers.Dependency(default=None)
    gate = providers.Dependency(default=None)  # a `WorkflowGate`: budgets

    templates = providers.Singleton(WorkflowTemplates)
    checker = providers.Singleton(
        WorkflowChecker,
        agents=agents,
        webhooks=webhooks,
        workflows=workflows,
        templates=templates,
    )
    places = providers.Singleton(RunPlaces, channels=channels)
    conversation = providers.Singleton(
        RunConversation,
        places=places,
        resolver=resolver,
        recorder=recorder,
        delivery=delivery,
        icons=icons,
    )
    # As an agent's call is decided, less the grants: the step says what it does.
    policy = providers.Singleton(
        RuleBasedApprovalPolicy,
        rules=providers.Callable(
            lambda deny, kept, ask: [deny, *(KeptRule(r) for r in kept), ask],
            deny_list_rule,
            kept_rules,
            tool_approval_rule,
        ),
    )
    tool_caller = providers.Singleton(
        WorkflowToolCaller, policy=policy, approvals=approvals, conversation=conversation
    )
    factory = providers.Singleton(
        RunFactory,
        workflows=workflows,
        audience=audience,
        authorizer=authorizer,
        ids=ids,
        clock=clock,
        config=config,
    )
    step_runners = providers.List(
        providers.Singleton(
            AgentStepRunner,
            asker=asker,
            agents=agents,
            audience=audience,
            places=places,
            templates=templates,
            documents=providers.Singleton(
                StepDocuments, artifacts=artifacts, conversations=conversations
            ),
        ),
        providers.Singleton(
            WebhookStepRunner, tool=send_webhook, caller=tool_caller, templates=templates
        ),
        providers.Singleton(
            MessageStepRunner, tool=send_message, caller=tool_caller, templates=templates
        ),
        providers.Singleton(
            ApproveStepRunner,
            approvals=approvals,
            conversation=conversation,
            templates=templates,
        ),
    )
    tester = providers.Singleton(
        StepTester, runners=step_runners, templates=templates, clock=clock, ids=ids
    )
    executor = providers.Singleton(
        WorkflowExecutor,
        runs=runs,
        users=users,
        runners=step_runners,
        factory=factory,
        conversation=conversation,
        templates=templates,
        clock=clock,
        config=config,
    )
    runner = providers.Singleton(
        WorkflowRunner,
        runs=runs,
        factory=factory,
        executor=executor,
        clock=clock,
        config=config,
        gate=gate,
    )
