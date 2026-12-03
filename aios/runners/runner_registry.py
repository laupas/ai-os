import logging

from aios.runners.runner_link import RunnerLink

log = logging.getLogger(__name__)


class RunnerRegistry:
    """The runners connected right now. A runner that connects again replaces its
    old link, whose runs end."""

    def __init__(self) -> None:
        self._links: dict[str, RunnerLink] = {}

    def connect(self, link: RunnerLink) -> None:
        old = self._links.get(link.runner_id)
        if old is not None and old is not link:
            old.shut()
        self._links[link.runner_id] = link
        log.info("runner %s connected (%s)", link.runner_id, link.platform or "unknown")

    def disconnect(self, link: RunnerLink) -> None:
        link.drop()
        if self._links.get(link.runner_id) is link:
            del self._links[link.runner_id]
            log.info("runner %s disconnected", link.runner_id)

    def links(self) -> list[RunnerLink]:
        return list(self._links.values())

    def link(self, runner_id: str) -> RunnerLink | None:
        return self._links.get(runner_id)

    def kick(self, runner_id: str) -> None:
        """Ends a runner's connection from this side, e.g. when it was removed."""
        link = self._links.pop(runner_id, None)
        if link is not None:
            link.shut()
