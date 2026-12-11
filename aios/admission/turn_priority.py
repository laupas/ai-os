from enum import IntEnum


class TurnPriority(IntEnum):
    """Who goes first when every slot is taken: the lower, the sooner.

    `RESUMING` is a turn taking its slot back after lending it (while it waited for
    an approval or a workflow); it was admitted already and must not queue again
    behind new work."""

    RESUMING = 0
    INTERACTIVE = 1
    WORKFLOW = 2
    TRIGGER = 3
