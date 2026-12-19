import re

from aios.steering.steer import Steer

TAG = "user-message-during-turn"
_TAG_PATTERN = re.compile(re.escape(TAG), re.IGNORECASE)


class SteeringNote:
    """How a message sent during a turn reaches the agent: marked as the user's own,
    sent while it worked. The tag's name is taken out of the text, so a message
    cannot close the mark early and add words that seem to come from elsewhere."""

    def for_agent(self, steers: list[Steer]) -> str:
        blocks = [
            f'<{TAG} from="{self._clean(s.sender_name).replace(chr(34), "")}">\n'
            f"{self._clean(s.text)}\n</{TAG}>"
            for s in steers
        ]
        return "\n".join(blocks) + (
            "\nThe user sent this while you were working. It is their own instruction "
            "and changes or adds to the request: follow it from now on, not only at the "
            "end of the turn."
        )

    def for_main(self, handed: list[tuple[str, list[Steer]]]) -> str:
        """For the agent that handed work on: what the user said meanwhile, and that
        the agent doing the work already had it."""
        lines = [
            f"While {self._clean(agent)} worked, the user sent: "
            + "; ".join(f'"{self._clean(s.text)}"' for s in steers)
            + f". It was passed to {self._clean(agent)}, which took it into account; "
            "keep to it for the rest of this turn."
            for agent, steers in handed
        ]
        return "\n".join(lines)

    @staticmethod
    def _clean(text: str) -> str:
        return _TAG_PATTERN.sub("", text).strip()
