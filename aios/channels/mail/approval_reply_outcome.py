from enum import StrEnum


class ApprovalReplyOutcome(StrEnum):
    ANSWERED = "answered"
    NOT_UNDERSTOOD = "not_understood"
    """It is that approval's sender replying to that approval mail, but the reply
    is not exactly one of the options: they are told so, nothing is answered."""
    REFUSED = "refused"
    """Some other check failed: dropped and logged, nothing is answered or sent."""
