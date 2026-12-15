from enum import StrEnum


class MailAuthResult(StrEnum):
    """One check's result as the receiving mail server reported it."""

    PASS = "pass"
    FAIL = "fail"
    GRAY = "gray"
    PROCESSING_FAILED = "processing_failed"
    UNKNOWN = "unknown"

    @classmethod
    def read(cls, value: object) -> "MailAuthResult":
        try:
            return cls(str(value).strip().lower())
        except ValueError:
            return cls.UNKNOWN
