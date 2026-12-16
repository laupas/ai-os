from abc import ABC, abstractmethod


class ProposalCheck(ABC):
    """Looks for something a proposed skill must not carry."""

    @abstractmethod
    def findings(self, text: str) -> list[str]:
        """What kinds of it `text` holds ("an email address"), never the values: a
        refusal must not repeat what it refuses."""
