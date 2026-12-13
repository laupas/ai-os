from dataclasses import dataclass

from aios.runners.runner_link import RunnerLink


@dataclass(frozen=True)
class OverflowSeat:
    """A place reserved on a runner for a turn that overflowed there: the runner,
    its link, and the run the place is held for, until `release`."""

    runner_id: str
    link: RunnerLink
    run_id: str

    def release(self) -> None:
        self.link.release(self.run_id)
