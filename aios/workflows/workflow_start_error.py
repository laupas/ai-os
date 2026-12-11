class WorkflowStartError(ValueError):
    """A workflow run that may not or cannot start: no such workflow, not for this
    user, inputs that do not fit, too many runs."""
