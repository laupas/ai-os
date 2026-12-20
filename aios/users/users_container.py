from dependency_injector import containers, providers

from aios.users.authorizer import Authorizer
from aios.users.default_groups import DefaultGroups
from aios.users.owner_bootstrapper import OwnerBootstrapper
from aios.users.permission_audience import PermissionAudience
from aios.users.right_activations import RightActivations
from aios.users.user_language import UserLanguage
from aios.users.voice_gate import VoiceGate


class UsersContainer(containers.DeclarativeContainer):
    users = providers.Dependency()
    groups = providers.Dependency()
    owner = providers.Dependency(default=None)
    ids = providers.Dependency()
    language = providers.Dependency()  # a getter: the installation's, as it is now
    activations = providers.Dependency()  # the `right-activations` collection
    clock = providers.Dependency()

    right_activations = providers.Singleton(RightActivations, activations=activations, clock=clock)
    authorizer = providers.Singleton(Authorizer, groups=groups, activations=right_activations)
    audience = providers.Singleton(PermissionAudience, authorizer=authorizer)
    user_language = providers.Singleton(UserLanguage, default=language)
    voice_gate = providers.Singleton(
        VoiceGate, users=users, authorizer=authorizer, languages=user_language
    )
    default_groups = providers.Singleton(DefaultGroups)
    bootstrapper = providers.Singleton(
        OwnerBootstrapper,
        users=users,
        groups=groups,
        default_groups=default_groups,
        owner=owner,
        ids=ids,
    )
