import asyncio
import re

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.catalog_error import CatalogError
from aios.connectors.code_connector_manifest import CodeConnectorManifest
from aios.connectors.code_connectors import CODE_KEY, SETTINGS_KEY, CodeConnectors
from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_probe import ConnectorProbe
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.connector_variable_names import VARIABLES_KEY, ConnectorVariableNames
from aios.entities.connectors.connector import Connector
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.connectors.sign_in_mode import SignInMode
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.variables.secret_extractor import SecretExtractor
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_field_state import VariableFieldState
from aios.variables.variable_resolver import VariableResolver
from aios.web.connector_check_request import ConnectorCheckRequest
from aios.web.connector_request import ConnectorRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

NAME = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")


class ConnectorRoutes(WebRoutes):
    """The MCP servers agents can be granted. For `manage_connectors`, except the list:
    anyone who may chat sees the connectors they can sign in to, with their own
    sign-in and, for a shared one, who signed it in; never a token, a config or
    somebody else's sign-in.

    A change applies to the next turn. The built-in `aios` server is listed but
    cannot be changed. Which agent may use a connector is set on the agent. A code
    connector's declared variables are saved as Variables with it; a second
    connector running the same code reads its own (`ConnectorVariableNames`), so it
    can work with another key or account.
    """

    def __init__(
        self,
        connectors: Collection[Connector],
        catalog: ConnectorCatalog,
        board: ConnectorStatusBoard,
        agents: AgentCatalog,
        audience: Audience,
        authorizer: ConnectorAuthorizer | None = None,
        tokens: ConnectorTokens | None = None,
        resolver: VariableResolver | None = None,
        probe: ConnectorProbe | None = None,
        secrets: SecretExtractor | None = None,
        code: CodeConnectors | None = None,
        variables: VariableCatalog | None = None,
        groups: Collection[Group] | None = None,
    ) -> None:
        self._variables = variables
        self._audience = audience
        self._fields = VariableFieldState(resolver) if resolver else None
        self._code = code
        self._secrets = secrets
        self._probe = probe
        self._resolver = resolver
        self._authorizer = authorizer
        self._tokens = tokens
        self._connectors = connectors
        self._catalog = catalog
        self._board = board
        self._agents = agents
        self._groups = groups

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/connectors", self._list)
        app.router.add_post("/api/connectors", self._create)
        app.router.add_put("/api/connectors/{name}", self._save)
        app.router.add_delete("/api/connectors/{name}", self._delete)
        app.router.add_post("/api/connectors/{name}/start", self._start)
        app.router.add_post("/api/connectors/{name}/check", self._check)
        app.router.add_post("/api/connectors/{name}/options/{list}", self._options)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.CHAT)
        if not caller.can(Permission.MANAGE_CONNECTORS):
            rows = [
                self._member_row(c, caller)
                for c in self._catalog.all()
                if c.enabled
                and self._audience.includes(caller.user, c.available_to)
                and self._sign_in(c, caller) is not None
            ]
            return web.json_response({"connectors": rows})
        builtin = {
            "id": ConnectorCatalog.BUILTIN,
            "description": "ai-os's own tools: data, messages, approvals, logs.",
            "config": None,
            "enabled": True,
            "builtin": True,
            "status": "built in",
            "tools": self._catalog.builtin_tools(),
            "seen_at": None,
        }
        rows = [builtin, *(self._row(c, caller) for c in self._catalog.all())]
        agents = self._agents.all()
        for row in rows:
            row["used_by"] = [a.name for a in agents if row["id"] in a.connectors]
        groups = sorted(self._groups.all(), key=lambda g: g.name.casefold()) if self._groups else []
        return web.json_response(
            {
                "connectors": rows,
                "library": self._library(),
                # Whom a connector can be made available to (the editor's choice).
                "groups": [
                    {"id": g.id, "name": g.name, "description": g.description} for g in groups
                ],
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        body = await RequestBody.parse(request, ConnectorRequest)
        name = body.name or ""
        if not NAME.match(name) or name == ConnectorCatalog.BUILTIN:
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits, - and _")
        if self._connectors.get(name) is not None:
            raise web.HTTPConflict(text=f"there is already a connector called {name}")
        connector, moved = await self._without_secrets(self._connector(name, body, None), caller)
        connector = self._own_variables(connector)
        manifest = self._manifest(connector)
        if CodeConnectors.is_code(connector) and manifest is None:
            raise web.HTTPBadRequest(text="there is no code connector of that name")
        await self._save_variables(connector, body.variables, caller)
        connector = await self._connectors.put(connector)
        row = {**self._row(connector, caller), "moved_secrets": moved}
        return web.json_response(row, status=201)

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        existing = self._existing(request)
        body = await RequestBody.parse(request, ConnectorRequest)
        connector, moved = await self._without_secrets(
            self._connector(existing.id, body, existing), caller
        )
        await self._save_variables(connector, body.variables, caller)
        connector = await self._connectors.put(connector)
        return web.json_response({**self._row(connector, caller), "moved_secrets": moved})

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        await self._connectors.delete(self._existing(request).id)
        return web.json_response({"ok": True})

    async def _start(self, request: web.Request) -> web.Response:
        """Starts the connector on its own, as a turn would, and says how it went."""
        caller = WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        connector = self._existing(request)
        if self._probe is None:
            raise web.HTTPServiceUnavailable(text="starting a connector is not available here")
        result = await self._probe.probe(connector.id, caller.user)
        return web.json_response(result.model_dump())

    async def _check(self, request: web.Request) -> web.Response:
        """A code connector's own check, with the settings and variable values typed
        but not saved yet; nothing is stored."""
        WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        connector = self._existing(request)
        manifest = self._manifest(connector)
        if self._code is None or manifest is None or not manifest.check:
            raise web.HTTPNotFound(text=f"{connector.id} has no test")
        launch = await self._typed_launch(request, connector, manifest)
        result = await asyncio.to_thread(self._code.check, launch)
        return web.json_response(result.model_dump())

    async def _options(self, request: web.Request) -> web.Response:
        """The choices a code connector offers for one of its settings, asked with
        the settings and variable values typed but not saved yet."""
        WebAuth.caller(request, Permission.MANAGE_CONNECTORS)
        connector = self._existing(request)
        manifest = self._manifest(connector)
        name = request.match_info["list"]
        if self._code is None or manifest is None or name not in manifest.option_lists():
            raise web.HTTPNotFound(text=f"{connector.id} offers no list {name}")
        launch = await self._typed_launch(request, connector, manifest)
        result = await asyncio.to_thread(self._code.options, launch, name)
        return web.json_response(result.model_dump())

    async def _typed_launch(
        self, request: web.Request, connector: Connector, manifest: CodeConnectorManifest
    ) -> dict:
        """How the connector would start with what the console has typed: its
        settings, and values for its declared variables over the stored ones."""
        body = await RequestBody.parse(request, ConnectorCheckRequest)
        if body.settings is not None:
            config = {**connector.config, SETTINGS_KEY: body.settings}
            connector = connector.model_copy(update={"config": config})
        launch = self._code.launch_config(connector) if self._code else None
        if launch is None:
            raise web.HTTPNotFound(text=f"{connector.id} is not a code connector")
        if self._resolver is not None:
            launch = self._resolver.expand(launch)
        # Typed under the names this connector reads, passed under the declared ones.
        mine = CodeConnectors.fields(connector, manifest)
        declared = {m.variable: f.variable for f, m in zip(manifest.variables, mine, strict=True)}
        typed = {
            declared[k]: v.strip() for k, v in body.variables.items() if k in declared and v.strip()
        }
        launch["env"] = {**launch["env"], **typed}
        return launch

    async def _without_secrets(
        self, connector: Connector, caller: WebCaller
    ) -> tuple[Connector, list[str]]:
        """A literal secret in the config becomes an encrypted variable: the config
        is a git repository."""
        if self._secrets is None:
            return connector, []
        config, moved = await self._secrets.extract(
            connector.id, connector.config, caller.user.name
        )
        return connector.model_copy(update={"config": config}), moved

    @staticmethod
    def _connector(name: str, body: ConnectorRequest, existing: Connector | None) -> Connector:
        return Connector(
            id=name,
            description=body.description,
            config=body.config,
            enabled=body.enabled,
            sign_in=body.sign_in or (existing.sign_in if existing else SignInMode.SHARED),
            shared_fallback=body.shared_fallback
            if body.shared_fallback is not None
            else bool(existing and existing.shared_fallback),
            available_to=body.available_to
            if "available_to" in body.model_fields_set
            else (existing.available_to if existing else None),
        )

    def _own_variables(self, connector: Connector) -> Connector:
        """A new code connector whose code another connector runs already reads its
        variables under names of its own, unless its config says which."""
        code = connector.config.get(CODE_KEY)
        manifest = self._manifest(connector)
        if manifest is None or not manifest.variables or VARIABLES_KEY in connector.config:
            return connector
        if not any(c.config.get(CODE_KEY) == code for c in self._connectors.all()):
            return connector
        names = {
            f.variable: ConnectorVariableNames.scoped(connector.id, f.variable)
            for f in manifest.variables
        }
        return connector.model_copy(update={"config": {**connector.config, VARIABLES_KEY: names}})

    def _manifest(self, connector: Connector) -> CodeConnectorManifest | None:
        return self._code.manifest_of(connector) if self._code else None

    def _library(self) -> list[dict]:
        if self._code is None:
            return []
        return [{"name": m.name, "description": m.description} for m in self._code.library.all()]

    async def _save_variables(
        self, connector: Connector, given: dict[str, str], caller: WebCaller
    ) -> None:
        """The values typed for a code connector's declared variables; an empty one
        keeps what is stored."""
        typed = {k: v.strip() for k, v in given.items() if v.strip()}
        if not typed:
            return
        manifest = self._manifest(connector)
        fields = (
            {f.variable: f for f in CodeConnectors.fields(connector, manifest)} if manifest else {}
        )
        unknown = sorted(set(typed) - set(fields))
        if unknown:
            raise web.HTTPBadRequest(text=f"{connector.id} declares no {', '.join(unknown)}")
        if self._variables is None:
            raise web.HTTPServiceUnavailable(text="variables cannot be set here")
        for name, value in typed.items():
            field = fields[name]
            try:
                await self._variables.save(
                    name,
                    value,
                    field.secret,
                    False,
                    f"{connector.id}: {field.label}",
                    caller.user.name,
                )
            except CatalogError as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc

    def _code_part(self, connector: Connector) -> dict | None:
        """For a code connector: what it is, its settings' schema, what is set on
        it, which are locked against agents, what applies, and its variables."""
        if self._code is None or not CodeConnectors.is_code(connector):
            return None
        manifest = self._manifest(connector)
        return {
            "name": connector.config.get(CODE_KEY),
            "found": manifest is not None,
            "description": manifest.description if manifest else "",
            "schema": manifest.settings if manifest else {},
            "settings": self._code.stored(connector),
            "locked": sorted(self._code.locked(connector)),
            "checkable": bool(manifest and manifest.check),
            "effective": self._code.settings(connector),
            "variables": [self._fields.row(f) for f in CodeConnectors.fields(connector, manifest)]
            if manifest and self._fields
            else [],
        }

    def _member_row(self, connector: Connector, caller: WebCaller) -> dict:
        """What somebody who does not manage connectors sees of one."""
        return {
            "id": connector.id,
            "description": connector.description,
            "config": None,
            "enabled": True,
            "builtin": False,
            "status": None,
            "tools": [],
            "seen_at": None,
            "used_by": [],
            "sign_in": self._sign_in(connector, caller),
        }

    def _row(self, connector: Connector, caller: WebCaller) -> dict:
        status = self._board.get(connector.id)
        return {
            **connector.model_dump(mode="json"),
            "builtin": False,
            "status": status.status if status else None,
            "error": status.error if status else None,
            "tools": status.tools if status else [],
            "seen_at": status.seen_at.isoformat() if status else None,
            # The entity's `sign_in` field is replaced by the state below; the mode
            # itself is kept here for the edit form.
            "sign_in_mode": connector.sign_in.value,
            "sign_in": self._sign_in(connector, caller),
            "token": self._token(connector),
            # Referred to as ${NAME} but set neither in the console nor the environment.
            "missing_variables": self._missing(connector),
            "code": self._code_part(connector),
        }

    def _missing(self, connector: Connector) -> list[str]:
        if self._resolver is None:
            return []
        manifest = self._manifest(connector)
        if manifest is None:
            return self._resolver.missing(connector.config)
        # A declared variable is missing only when it is required and has no default.
        fields = CodeConnectors.fields(connector, manifest)
        declared = {f.variable for f in fields}
        env = ConnectorVariableNames.renamed(
            manifest.env, ConnectorVariableNames.mapping(connector.config)
        )
        oauth = connector.config.get(ConnectorCatalog.OAUTH_KEY) or {}
        undeclared = [*self._resolver.missing(env), *self._resolver.missing(oauth)]
        required = self._fields.missing(fields) if self._fields else []
        return sorted({*required, *(n for n in undeclared if n not in declared)})

    def _token(self, connector: Connector) -> dict | None:
        """For a server that gets its own `Authorization` header: the variables that
        header is made of, and which of them are still unset. Never a value."""
        header = self._authorizer.own_authorization(connector.id) if self._authorizer else None
        if header is None:
            return None
        names = sorted(self._resolver.references(header)) if self._resolver else []
        missing = self._resolver.missing(header) if self._resolver else []
        return {"variables": names, "missing": missing}

    def _sign_in(self, connector: Connector, caller: WebCaller) -> dict | None:
        """Whether it can be signed in to, and how: the caller's own sign-in for a
        per-user connector, the shared one where it is used (and always for whoever
        manages connectors), and how many users signed in (for them only). Never a
        token, and never another user's sign-in or account."""
        if self._authorizer is None or not self._authorizer.can_sign_in(connector.id):
            return None
        admin = caller.can(Permission.MANAGE_CONNECTORS)
        per_user = connector.sign_in is SignInMode.PER_USER
        tokens = self._tokens
        mine = tokens.of_user(connector.id, caller.user.id) if tokens and per_user else None
        shared = tokens.shared(connector.id) if tokens else None
        show_shared = admin or not per_user or connector.shared_fallback
        return {
            "mode": connector.sign_in.value,
            "shared_fallback": connector.shared_fallback,
            "mine": self._state(mine, show_account=True) if per_user else None,
            "shared": self._state(shared, show_account=admin) if show_shared else None,
            "users": tokens.users_signed_in(connector.id) if tokens and admin else None,
        }

    def _state(self, token: ConnectorToken | None, show_account: bool) -> dict:
        """One sign-in's state. Who the account is goes to its own user, and for
        the shared one to whoever manages connectors, never to anyone else. An
        expired one is not signed in: turns go without it."""
        account = token.account if token and show_account else None
        expired = bool(token and self._tokens and self._tokens.expired(token))
        return {
            "signed_in": token is not None and not expired,
            "expired": expired,
            "by": token.signed_in_by if token else None,
            "at": token.signed_in_at.isoformat() if token and token.signed_in_at else None,
            "expires_at": token.expires_at.isoformat() if token and token.expires_at else None,
            "renewable": bool(token and token.refresh_token),
            "account": account.model_dump() if account else None,
        }

    def _existing(self, request: web.Request) -> Connector:
        name = request.match_info["name"]
        connector = self._connectors.get(name)
        if connector is None:
            if name == ConnectorCatalog.BUILTIN:
                raise web.HTTPConflict(text="the built-in aios connector cannot be changed")
            raise web.HTTPNotFound(text="no such connector")
        return connector
