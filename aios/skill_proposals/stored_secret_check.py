import logging
import os
import re

from aios.entities.variables.variable import Variable
from aios.skill_proposals.proposal_check import ProposalCheck
from aios.storage.collection import Collection
from aios.variables.variable_resolver import VariableResolver

log = logging.getLogger(__name__)

_SECRET_NAME = re.compile(r"(?i)KEY|TOKEN|SECRET|PASSWORD|PASSWD|PWD|CREDENTIAL")
_SHORTEST = 8


class StoredSecretCheck(ProposalCheck):
    """The values ai-os actually holds: every secret variable, and every environment
    variable named like a secret (ai-os's own keys and tokens). An agent that saw
    one in a tool result could otherwise copy it into a skill word for word."""

    def __init__(self, variables: Collection[Variable], resolver: VariableResolver) -> None:
        self._variables = variables
        self._resolver = resolver

    def findings(self, text: str) -> list[str]:
        if any(v in text for v in self._values()):
            return ["the value of a secret ai-os keeps"]
        return []

    def _values(self) -> list[str]:
        values = [v for n, v in os.environ.items() if _SECRET_NAME.search(n)]
        for variable in self._variables.filter(lambda v: v.secret):
            try:
                value = self._resolver.value_of(variable.id)
            except Exception:
                log.warning("could not read the secret %s to check a proposal", variable.id)
                continue
            if value:
                values.append(value)
        return [v for v in values if len(v) >= _SHORTEST]
