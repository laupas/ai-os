import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from aios.channels.channel_directory import ChannelDirectory
from aios.channels.owner_notice import OwnerNotice
from aios.common.clock import Clock
from aios.config.icons_config import IconsConfig
from aios.entities.users.user import User
from aios.storage.collection import Collection

log = logging.getLogger(__name__)

TEXT = "ai-os started and is ready."


class StartupNotice:
    """Tells the owners that ai-os has started, on every enabled channel that can
    open a conversation by itself and that the owner has an account on.

    A start within `quiet` of the last notice says nothing, so a crash loop does not
    post once per restart. The time of the last notice is kept in `marker`, a file
    in the data dir, because it has to outlive the process. Best effort throughout:
    a failure here is logged and never stops ai-os from starting.
    """

    def __init__(
        self,
        users: Collection[User],
        channels: ChannelDirectory,
        clock: Clock,
        marker: Path,
        quiet: timedelta = timedelta(minutes=10),
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._owners = OwnerNotice(users, channels)
        self._clock = clock
        self._marker = marker
        self._quiet = quiet
        self._icons = icons

    async def run(self) -> None:
        try:
            now = self._clock.now()
            last = self._last_notice()
            if last is not None and now - last < self._quiet:
                log.info("startup notice skipped: the last one was at %s", last)
                return
            self._marker.parent.mkdir(parents=True, exist_ok=True)
            self._marker.write_text(now.isoformat())
            await self._post()
        except Exception:
            log.exception("startup notice failed")

    async def _post(self) -> None:
        await self._owners.send(self._icons().mark("started") + TEXT)

    def _last_notice(self) -> datetime | None:
        try:
            return datetime.fromisoformat(self._marker.read_text().strip())
        except (FileNotFoundError, ValueError):
            return None
