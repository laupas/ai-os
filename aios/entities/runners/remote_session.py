from pydantic import BaseModel


class RemoteSession(BaseModel):
    """The agent session a delegated agent left on a runner, to continue the next
    time the same conversation hands it work. `id` is `<conversation>.<agent>`.
    On another runner it cannot be continued, and the run starts afresh."""

    id: str
    session_id: str
