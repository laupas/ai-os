import re

from aios.knowledge.stop_words import StopWords

WORD = re.compile(r"[\w\-./]+", re.UNICODE)
MAX_TERMS = 32


class FtsQuery:
    """A question as an FTS5 query: every word quoted (so nothing in it is FTS5
    syntax), any of them may match, BM25 ranks those matching more and rarer words
    first. `SOP_QMS_DEV_001` stays one quoted term, which FTS5 reads as the phrase
    of its parts. Common words (`StopWords`) are left out, unless nothing else is
    left."""

    @staticmethod
    def of(text: str) -> str:
        words = [w.strip("-./") for w in WORD.findall(text)]
        words = [w for w in words if len(w) >= 2 or w.isdigit()]
        telling = [w for w in words if not StopWords.contains(w)] or words
        terms: list[str] = []
        for word in telling:
            quoted = '"' + word.replace('"', '""') + '"'
            if quoted not in terms:
                terms.append(quoted)
        return " OR ".join(terms[:MAX_TERMS])
