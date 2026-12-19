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
    # {budget} is e.g. "user pascal, month"; {spent} and {limit} are dollars.
    Phrase.OVER_BUDGET: {
        Language.EN: (
            "Not started: the budget {budget} is used up ({spent} of {limit} USD{estimated}). "
            "An administrator can raise it or grant an extension in Settings → Budgets."
        ),
        Language.DE: (
            "Nicht gestartet: Das Budget {budget} ist aufgebraucht ({spent} von {limit} USD"
            "{estimated}). Eine Administratorin oder ein Administrator kann es unter "
            "Einstellungen → Budgets erhöhen oder verlängern."
        ),
        Language.FR: (
            "Non démarré : le budget {budget} est épuisé ({spent} sur {limit} USD{estimated}). "
            "Un administrateur peut l'augmenter ou accorder une rallonge dans Paramètres → "
            "Budgets."
        ),
        Language.IT: (
            "Non avviato: il budget {budget} è esaurito ({spent} di {limit} USD{estimated}). "
            "Un amministratore può aumentarlo o concedere un'estensione in Impostazioni → "
            "Budget."
        ),
        Language.PL: (
            "Nie uruchomiono: budżet {budget} został wyczerpany ({spent} z {limit} USD"
            "{estimated}). Administrator może go zwiększyć lub przyznać rozszerzenie w "
            "Ustawienia → Budżety."
        ),
    },
    Phrase.BUDGET_WARNING: {
        Language.EN: (
            "The budget {budget} is {percent}% used ({spent} of {limit} USD{estimated}). "
            "At 100% new requests that count against it are refused."
        ),
        Language.DE: (
            "Das Budget {budget} ist zu {percent}% verbraucht ({spent} von {limit} USD"
            "{estimated}). Bei 100% werden neue Anfragen, die darauf zählen, abgelehnt."
        ),
        Language.FR: (
            "Le budget {budget} est utilisé à {percent} % ({spent} sur {limit} USD{estimated}). "
            "À 100 %, les nouvelles demandes qui y comptent sont refusées."
        ),
        Language.IT: (
            "Il budget {budget} è usato al {percent}% ({spent} di {limit} USD{estimated}). "
            "Al 100% le nuove richieste che vi contano vengono rifiutate."
        ),
        Language.PL: (
            "Budżet {budget} jest wykorzystany w {percent}% ({spent} z {limit} USD"
            "{estimated}). Przy 100% nowe żądania, które się do niego liczą, są odrzucane."
        ),
    },
    # Appended to the amounts when the costs are estimates (a subscription).
    Phrase.BUDGET_ESTIMATED: {
        Language.EN: ", estimated",
        Language.DE: ", geschätzt",
        Language.FR: ", estimé",
        Language.IT: ", stimato",
        Language.PL: ", szacunkowo",
    },
    Phrase.STEER_TAKEN: {
        Language.EN: "Got it: {text}",
        Language.DE: "Verstanden: {text}",
        Language.FR: "Bien reçu : {text}",
        Language.IT: "Ricevuto: {text}",
        Language.PL: "Przyjęto: {text}",
    },
    Phrase.STEER_AFTER_QUESTION: {
        Language.EN: "Answer the question above with its buttons; your message follows.",
        Language.DE: "Beantworte die Frage oben mit ihren Knöpfen; deine Nachricht folgt danach.",
        Language.FR: "Répondez à la question ci-dessus avec ses boutons ; votre message suivra.",
        Language.IT: "Rispondi alla domanda sopra con i suoi pulsanti; il tuo messaggio segue.",
        Language.PL: (
            "Odpowiedz na pytanie powyżej przyciskami; twoja wiadomość zostanie przekazana potem."
        ),
    },
}


class Phrases:
    """The fixed sentences ai-os says by itself, in the language of whom it says them
    to. Each phrase has every language: a test holds that."""

    @staticmethod
    def text(phrase: Phrase, language: Language) -> str:
        return _TEXTS[phrase][language]
