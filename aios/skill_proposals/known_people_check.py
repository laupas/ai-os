import re

from aios.entities.users.user import User
from aios.skill_proposals.proposal_check import ProposalCheck
from aios.storage.collection import Collection

# Parts of a name that are words, not people: a user called "Family Admin" does not
# make every "admin" in a method about them.
_GENERIC = frozenset(
    {"admin", "administrator", "owner", "user", "guest", "visitor", "bot", "test", "team"}
    | {"family", "home", "office", "work", "the", "and", "von", "van", "der", "de", "la"}
)
_SHORTEST_PART = 3
_SHORTEST_ADDRESS = 5


class KnownPeopleCheck(ProposalCheck):
    """The people ai-os knows: each user's name and its parts, their aliases and
    the addresses of their accounts (a Slack id, a phone number, a mail address). A
    method names a role (`<recipient>`, "the user"), never a person; who a person is
    belongs in memories."""

    def __init__(self, users: Collection[User]) -> None:
        self._users = users

    def findings(self, text: str) -> list[str]:
        found: list[str] = []
        users = self._users.all()
        names = {n for u in users for n in self._names(u)}
        if any(self._mentions(text, n) for n in names):
            found.append("the name of a person ai-os knows")
        addresses = {a.address for u in users for a in u.accounts}
        if any(len(a) >= _SHORTEST_ADDRESS and a.casefold() in text.casefold() for a in addresses):
            found.append("an account of a person ai-os knows")
        return found

    @staticmethod
    def _names(user: User) -> set[str]:
        whole = {n.strip() for n in [user.name, *user.aliases] if n.strip()}
        parts = {p for n in whole for p in re.split(r"[\s\-]+", n)}
        return {
            n for n in whole | parts if len(n) >= _SHORTEST_PART and n.casefold() not in _GENERIC
        }

    @staticmethod
    def _mentions(text: str, name: str) -> bool:
        return re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text, re.IGNORECASE) is not None
