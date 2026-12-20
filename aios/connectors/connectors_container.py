from dependency_injector import containers, providers

from aios.approvals.liftable_rule import LiftableRule
from aios.connectors.code_connector_approval_rule import CodeConnectorApprovalRule
from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.code_connector_sign_in import CodeConnectorSignIn
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.connectors.connector_relay import ConnectorRelay
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.connectors.connector_token_migration import ConnectorTokenMigration
from aios.connectors.connector_token_renewer import ConnectorTokenRenewer
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.oauth_client import OAuthClient


class ConnectorsContainer(containers.DeclarativeContainer):
    """Connectors, what the last turn said about them, and their OAuth sign-in."""

    connectors = providers.Dependency()
    tokens = providers.Dependency()
    expander = providers.Dependency(default=None)
    builtin_tools = providers.Dependency()
    clock = providers.Dependency()
    box = providers.Dependency()
    code_roots = providers.Dependency(default=[])
    state_root = providers.Dependency()
    timezone = providers.Dependency(default=lambda: "UTC")
    tools_file = providers.Dependency(default=None)
    tool_approvals = providers.Dependency()
    token_files = providers.Dependency(default=None)
    # The standing rules ("allow from now on") that may skip a code connector's question.
    allow_rules = providers.Dependency(default=providers.Object(None))
    allow_rule_uses = providers.Dependency(default=providers.Object(None))

    code = providers.Singleton(
        CodeConnectors,
        library=providers.Singleton(CodeConnectorLibrary, roots=code_roots),
        state_root=state_root,
        timezone=timezone,
        resolver=expander,
    )

    token_store = providers.Singleton(
        ConnectorTokens, tokens=tokens, box=box, clock=clock, files=token_files
    )
    relay = providers.Singleton(ConnectorRelay, opener=providers.Singleton(ConnectorClientOpener))
    migration = providers.Singleton(ConnectorTokenMigration, tokens=token_store)
    catalog = providers.Singleton(
        ConnectorCatalog,
        connectors=connectors,
        builtin_tools=builtin_tools,
        tokens=token_store,
        expander=expander,
        code=code,
    )
    approval_rule = providers.Singleton(
        LiftableRule.around,
        rule=providers.Singleton(
            CodeConnectorApprovalRule, catalog=catalog, code=code, approvals=tool_approvals
        ),
        rules=allow_rules,
        uses=allow_rule_uses,
    )

    board = providers.Singleton(ConnectorStatusBoard, clock=clock, tools_file=tools_file)
    authorizer = providers.Singleton(
        ConnectorAuthorizer,
        connectors=catalog,
        tokens=token_store,
        client=providers.Singleton(OAuthClient),
        clock=clock,
        code_sign_in=providers.Singleton(CodeConnectorSignIn, catalog=catalog),
    )
    renewer = providers.Singleton(ConnectorTokenRenewer, authorizer=authorizer)
