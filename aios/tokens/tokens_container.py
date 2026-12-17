from dependency_injector import containers, providers

from aios.tokens.api_tokens import ApiTokens
from aios.web.client_address import ClientAddress


class TokensContainer(containers.DeclarativeContainer):
    """The tokens of programs, runners and embedded chats (`ApiTokens`): one store,
    shared by the runners and the web routes that take them."""

    tokens = providers.Dependency()
    clock = providers.Dependency()
    trusted_proxies = providers.Dependency(default=[])

    address = providers.Singleton(ClientAddress, trusted_proxies=trusted_proxies)
    api_tokens = providers.Singleton(ApiTokens, tokens=tokens, clock=clock, address=address)
