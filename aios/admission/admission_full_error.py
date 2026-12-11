class AdmissionFullError(Exception):
    """Every slot is taken and the queue is full: the turn is refused, not queued."""
