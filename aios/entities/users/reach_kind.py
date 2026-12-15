from enum import StrEnum


class ReachKind(StrEnum):
    """A kind of conversation ai-os opens for a user by itself (`Reach`)."""

    RUNS = "runs"
    QUESTIONS = "questions"
    SYSTEM = "system"
