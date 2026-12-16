from collections.abc import Callable

from aios.budgets.budget_status import BudgetStatus
from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.entities.users.language import Language


class BudgetMessages:
    """What ai-os says about a budget, in the reader's language, marked as an
    estimate when ai-os signs in to Claude with a subscription."""

    def __init__(self, estimated: Callable[[], bool]) -> None:
        self._estimated = estimated

    def refused(self, status: BudgetStatus, language: Language) -> str:
        return Phrases.text(Phrase.OVER_BUDGET, language).format(**self._fields(status, language))

    def warning(self, status: BudgetStatus, language: Language) -> str:
        return Phrases.text(Phrase.BUDGET_WARNING, language).format(
            **self._fields(status, language)
        )

    def for_owners(self, status: BudgetStatus, user_name: str | None) -> str:
        """English, like ai-os's other notices to owners."""
        by = f" (last by {user_name})" if user_name else ""
        if status.fraction >= 1.0:
            what = "is used up"
        else:
            what = f"is {round(status.fraction * 100)}% used"
        return (
            f"The budget {status.label()} {what}{by}: "
            f"{status.spent_usd:.2f} of {status.allowance_usd:.2f} USD"
            f"{', estimated' if self._estimated() else ''}."
        )

    def _fields(self, status: BudgetStatus, language: Language) -> dict[str, str]:
        return {
            "budget": status.label(),
            "spent": f"{status.spent_usd:.2f}",
            "limit": f"{status.allowance_usd:.2f}",
            "percent": str(round(status.fraction * 100)),
            "estimated": (
                Phrases.text(Phrase.BUDGET_ESTIMATED, language) if self._estimated() else ""
            ),
        }
