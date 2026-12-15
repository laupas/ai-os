import logging
import re

from aios.channels.mail.parsed_mail import ParsedMail
from aios.entities.agents.agent import Agent
from aios.entities.mail.mail_route import MailRoute
from aios.entities.mail.mail_route_senders import MailRouteSenders
from aios.entities.users.user import User
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.users.audience import Audience

log = logging.getLogger(__name__)


class MailRouter:
    """Picks the route a mail takes (`mail-routes/<id>.yaml`): by the address it
    was delivered to at the inbound domain and by its subject, never by its text.
    The highest priority wins, ties by id.

    A route counts only if whoever the run acts as may use its agent or workflow
    (`available_to`), as in a chat: a mail cannot reach further than its sender
    could by writing in the console. With no `user` (a stranger), only routes
    for anyone are looked at."""

    def __init__(
        self,
        routes: Collection[MailRoute],
        agents: Collection[Agent],
        workflows: Collection[Workflow],
        users: Collection[User],
        audience: Audience,
    ) -> None:
        self._routes = routes
        self._agents = agents
        self._workflows = workflows
        self._users = users
        self._audience = audience

    def route(self, mail: ParsedMail, domain: str | None, user: User | None) -> MailRoute | None:
        local_parts = self._local_parts(mail.recipients, domain)
        candidates = sorted(
            (r for r in self._routes.all() if r.enabled and self._matches(r, mail, local_parts)),
            key=lambda r: (-r.priority, r.id),
        )
        for route in candidates:
            if user is None and route.senders is not MailRouteSenders.ANYONE:
                continue
            if self._usable(route, user):
                return route
            log.info("mail route %s skipped: not available to whom it would run as", route.id)
        return None

    def run_user(self, route: MailRoute, sender: User | None) -> User | None:
        """Whom a run of `route` acts as: the sender, or for a route that takes
        anyone and a sender who is no user, its `run_as`."""
        if sender is not None:
            return sender
        if route.run_as is None:
            return None
        found = self._users.get(route.run_as)
        if found is not None:
            return found
        return next((u for u in self._users.all() if u.name == route.run_as), None)

    def _usable(self, route: MailRoute, sender: User | None) -> bool:
        user = self.run_user(route, sender)
        if user is None:
            return False
        if route.agent is not None:
            agent = self._agents.get(route.agent)
            return (
                agent is not None
                and agent.enabled
                and self._audience.includes(user, agent.available_to)
            )
        workflow = self._workflows.get(route.workflow or "")
        return (
            workflow is not None
            and workflow.enabled
            and self._audience.includes(user, workflow.available_to)
        )

    @staticmethod
    def _local_parts(recipients: list[str], domain: str | None) -> set[str]:
        domain = (domain or "").lower()
        return {
            address.split("@", 1)[0]
            for address in recipients
            if "@" in address and (not domain or address.split("@", 1)[1] == domain)
        }

    @staticmethod
    def _matches(route: MailRoute, mail: ParsedMail, local_parts: set[str]) -> bool:
        if route.match.to and not set(route.match.to) & local_parts:
            return False
        if route.match.subject is not None and not re.search(route.match.subject, mail.subject):
            return False
        return True
