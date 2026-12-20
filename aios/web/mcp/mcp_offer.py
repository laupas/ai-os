from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.permission_families import PermissionFamilies

ALL = "*"


class McpOffer:
    """Which connector tools a user may call directly over MCP: what their groups
    offer (`Group.mcp_tools`), all of them together, counting only groups that give
    the `mcp` right themselves (`administer` brings it). A group without it offers
    nothing, whatever its list says, so no group hands out MCP tools it does not
    let its members use. Nothing is offered unless a group says so."""

    def __init__(self, groups: Collection[Group]) -> None:
        self._groups = groups

    def of(self, user: User) -> dict[str, set[str]]:
        """Connector to the tools offered to `user` (`*`: all of them)."""
        offered: dict[str, set[str]] = {}
        for group_id in user.group_ids:
            group = self._groups.get(group_id)
            if group is None or not self._grants_mcp(group):
                continue
            for connector, tools in group.mcp_tools.items():
                offered.setdefault(connector, set()).update(tools)
        return offered

    @staticmethod
    def _grants_mcp(group: Group) -> bool:
        """As a token has it: not through a powerful right, which a token never holds."""
        return any(
            not p.powerful and Permission.MCP in PermissionFamilies.expand({p})
            for p in group.permissions
        )

    def offers(self, user: User, connector: str, tool: str) -> bool:
        tools = self.of(user).get(connector, set())
        return ALL in tools or tool in tools
