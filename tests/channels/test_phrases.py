from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.entities.users.language import Language


def test_every_phrase_is_there_in_every_language() -> None:
    for phrase in Phrase:
        texts = {language: Phrases.text(phrase, language) for language in Language}
        assert all(t.strip() for t in texts.values()), phrase
        # A language left in English would pass as present: each must be its own.
        others = [t for lang, t in texts.items() if lang is not Language.EN]
        assert texts[Language.EN] not in others or phrase is Phrase.STOPPED, phrase
