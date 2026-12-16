from aios.common.data_fence import DataFence

PASSAGE_CHARS = 1200


class RerankPrompt:
    """The question and the passages, each fenced as data, and what to answer: the
    numbers of the passages that answer the question, best first."""

    @staticmethod
    def of(query: str, passages: list[str]) -> str:
        parts = [
            "Rank the passages below by how well they answer the question. Reply with "
            "the passage numbers only, best first, comma separated, leaving out those "
            "that do not help at all. No other words.",
            DataFence.wrap(query, "The question."),
        ]
        for number, text in enumerate(passages, start=1):
            parts.append(DataFence.wrap(text, f"Passage {number}.", max_chars=PASSAGE_CHARS))
        return "\n\n".join(parts)
