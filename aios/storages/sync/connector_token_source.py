from urllib.parse import urlsplit

from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.entities.users.user import User
from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.sync_provider import SyncProvider


class ConnectorTokenSource:
    """A user's own sign-in to a connector, as the token a sync calls its service
    with. Only a connector that signs in with that service itself (`oauth:` with the
    provider's token endpoint) qualifies: a token issued for an MCP server is no
    use to Graph or Drive."""

    def __init__(self, connectors: ConnectorCatalog, authorizer: ConnectorAuthorizer) -> None:
        self._connectors = connectors
        self._authorizer = authorizer

    def problem(self, connector: str, provider: SyncProvider) -> str | None:
        """Why `connector` cannot read `provider`'s folders, or None."""
        if self._connectors.get(connector) is None:
            return f"there is no connector called {connector}"
        oauth = self._connectors.oauth_of(connector)
        host = urlsplit(oauth.token_endpoint).netloc.lower() if oauth else ""
        if oauth is None or host not in provider.token_hosts:
            return f"the connector {connector} does not sign in with {provider.label}'s own sign-in"
        if not provider.reads_with(list(oauth.scopes)):
            return (
                f"the connector {connector} asks for no access to {provider.label} files: "
                "add a scope that reads them to its sign-in"
            )
        return None

    def usable(self, providers: list[SyncProvider]) -> list[str]:
        """The connectors that can read some provider's folders, for the editor."""
        return sorted(
            c.id
            for c in self._connectors.all()
            if any(self.problem(c.id, p) is None for p in providers)
        )

    def candidates(self, provider: SyncProvider) -> list[str]:
        """The connectors that can read this provider's folders: the one a pasted
        folder is read with, or the choice when there are several."""
        return sorted(c.id for c in self._connectors.all() if self.problem(c.id, provider) is None)

    async def token(
        self, connector: str, user: User, provider: SyncProvider, renew: bool = False
    ) -> str:
        problem = self.problem(connector, provider)
        if problem is not None:
            raise StorageSyncError(problem)
        token = await self._authorizer.fresh(connector, user.id, force=renew)
        if token is None or not token.access_token:
            raise StorageSyncError(
                f"{user.name} has no working sign-in to {connector}: sign in on the Connectors page"
            )
        return token.access_token
