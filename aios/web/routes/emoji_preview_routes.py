from collections.abc import Callable

from aiohttp import web

from aios.channels.teams.teams_emoji import TeamsEmoji
from aios.config.app_config import AppConfig
from aios.config.channel_config import ChannelConfig
from aios.entities.users.permission import Permission
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

MAX_NAMES = 50


class EmojiPreviewRoutes(WebRoutes):
    """Which character an emoji shortcode is, for the console's Icons card: what
    Teams shows for it (`TeamsEmoji`, with `channels.teams.emoji` as saved now).
    Slack shows the same for every standard one. Administrators only."""

    def __init__(self, config: Callable[[], AppConfig]) -> None:
        self._config = config

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/settings/emoji", self._preview)

    async def _preview(self, request: web.Request) -> web.Response:
        """The character for each shortcode in `names` (comma separated, without
        colons), or null for one that is not known."""
        WebAuth.caller(request, Permission.ADMINISTER)
        names = [n.strip().strip(":") for n in request.query.get("names", "").split(",")]
        names = [n for n in names if n][:MAX_NAMES]
        teams = self._config().channels.get("teams", ChannelConfig())
        emoji = TeamsEmoji(teams.emoji)
        return web.json_response({"emoji": {name: emoji.character(name) for name in names}})
