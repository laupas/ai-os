from aios.channels.phrase import Phrase
from aios.entities.users.language import Language

_TEXTS: dict[Phrase, dict[Language, str]] = {
    Phrase.NOT_ALLOWED: {
        Language.EN: "Sorry, you are not allowed to use ai-os.",
        Language.DE: "Entschuldigung, du darfst ai-os nicht verwenden.",
        Language.FR: "Désolé, vous n'êtes pas autorisé à utiliser ai-os.",
        Language.IT: "Spiacente, non sei autorizzato a usare ai-os.",
        Language.PL: "Przepraszamy, nie masz uprawnień do korzystania z ai-os.",
    },
    Phrase.STOPPED: {
        Language.EN: "Stopped.",
        Language.DE: "Angehalten.",
        Language.FR: "Arrêté.",
        Language.IT: "Interrotto.",
        Language.PL: "Zatrzymano.",
    },
    Phrase.NO_IMAGE: {
        Language.EN: "I could not open that image.",
        Language.DE: "Ich konnte dieses Bild nicht öffnen.",
        Language.FR: "Je n'ai pas pu ouvrir cette image.",
        Language.IT: "Non sono riuscito ad aprire questa immagine.",
        Language.PL: "Nie udało mi się otworzyć tego obrazu.",
    },
    Phrase.NO_VOICE: {
        Language.EN: "I could not listen to that voice note.",
        Language.DE: "Ich konnte diese Sprachnachricht nicht anhören.",
        Language.FR: "Je n'ai pas pu écouter ce message vocal.",
        Language.IT: "Non sono riuscito ad ascoltare questo messaggio vocale.",
        Language.PL: "Nie udało mi się odsłuchać tej wiadomości głosowej.",
    },
    Phrase.NO_VOICE_RIGHT: {
        Language.EN: "Voice notes are not switched on for you; please type instead.",
        Language.DE: (
            "Sprachnachrichten sind für dich nicht eingeschaltet; bitte schreib stattdessen."
        ),
        Language.FR: "Les messages vocaux ne sont pas activés pour vous ; veuillez plutôt écrire.",
        Language.IT: "I messaggi vocali non sono attivi per te; scrivi invece, per favore.",
        Language.PL: "Wiadomości głosowe nie są dla Ciebie włączone; napisz, proszę.",
    },
    # The default of `ai_notice.message_footer`; a footer set in aios.yaml is used as it is.
    Phrase.AI_FOOTER: {
        Language.EN: "Written by an AI assistant on behalf of {user}.",
        Language.DE: "Von einem KI-Assistenten im Auftrag von {user} geschrieben.",
        Language.FR: "Rédigé par un assistant IA pour le compte de {user}.",
        Language.IT: "Scritto da un assistente IA per conto di {user}.",
        Language.PL: "Napisane przez asystenta AI w imieniu {user}.",
    },
}


class Phrases:
    """The fixed sentences ai-os says by itself, in the language of whom it says them
    to. Each phrase has every language: a test holds that."""

    @staticmethod
    def text(phrase: Phrase, language: Language) -> str:
        return _TEXTS[phrase][language]
