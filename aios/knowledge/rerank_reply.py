import re


class RerankReply:
    """Reads the order out of the model's reply: passage numbers (1-based), best
    first. Numbers out of range and repeats are dropped; passages it left out
    follow in the search's own order, so a reply can reorder but never lose one.
    Only numbers are read, so text a passage smuggled into the reply can move
    passages, never add words to what the agent sees."""

    @staticmethod
    def order(reply: str, count: int) -> list[int]:
        chosen: list[int] = []
        for match in re.findall(r"\d+", reply):
            index = int(match) - 1
            if 0 <= index < count and index not in chosen:
                chosen.append(index)
        if not chosen:
            raise ValueError(f"the reply named no passage: {reply[:200]!r}")
        return chosen + [i for i in range(count) if i not in chosen]
