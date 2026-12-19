from dependency_injector import containers, providers

from aios.steering.steering_inbox import SteeringInbox


class SteeringContainer(containers.DeclarativeContainer):
    """Messages sent during a turn that go into it: one inbox for the gateway, which
    offers them, and the engine, whose hook hands them over (`SteeringHook`)."""

    inbox = providers.Singleton(SteeringInbox)
