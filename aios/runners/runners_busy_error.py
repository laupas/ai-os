from aios.runners.no_runner_error import NoRunnerError


class RunnersBusyError(NoRunnerError):
    """Every runner that fits is connected but has no room right now."""
