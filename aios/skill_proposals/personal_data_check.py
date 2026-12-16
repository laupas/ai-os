import re

from aios.skill_proposals.proposal_check import ProposalCheck

_EMAIL = re.compile(r"[\w.+\-]+@(?P<domain>[\w\-]+(?:\.[\w\-]+)+)")
_EXAMPLE_DOMAIN = re.compile(r"(?i)(?:^|\.)(?:example(?:\.\w+)?|localhost|invalid|test)$")
# A number to dial: an international or national prefix, then 8 to 14 more digits.
_PHONE = re.compile(r"(?<![\w.])(?:\+|00|0)\d[\d \-/().]{6,18}\d(?![\w])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?\b")
_CARD = re.compile(r"\b\d(?:[ \-]?\d){12,18}\b")


class PersonalDataCheck(ProposalCheck):
    """Data that points at a person: mail addresses (except example ones), phone
    numbers, IBANs and card numbers, the last two only when their check digits
    hold, so an order number is not mistaken for one."""

    def findings(self, text: str) -> list[str]:
        found: list[str] = []
        if any(not _EXAMPLE_DOMAIN.search(m.group("domain")) for m in _EMAIL.finditer(text)):
            found.append("an email address")
        if any(9 <= sum(c.isdigit() for c in m.group()) <= 15 for m in _PHONE.finditer(text)):
            found.append("a phone number")
        if any(self._iban(m.group()) for m in _IBAN.finditer(text)):
            found.append("a bank account number (IBAN)")
        if any(self._luhn(m.group()) for m in _CARD.finditer(text)):
            found.append("a card number")
        return found

    @staticmethod
    def _iban(candidate: str) -> bool:
        iban = candidate.replace(" ", "")
        moved = iban[4:] + iban[:4]
        digits = "".join(str(int(c, 36)) for c in moved)
        return 15 <= len(iban) <= 34 and int(digits) % 97 == 1

    @staticmethod
    def _luhn(candidate: str) -> bool:
        digits = [int(c) for c in candidate if c.isdigit()]
        if not 13 <= len(digits) <= 19:
            return False
        total = 0
        for i, d in enumerate(reversed(digits)):
            if i % 2:
                d = d * 2 - 9 if d > 4 else d * 2
            total += d
        return total % 10 == 0
