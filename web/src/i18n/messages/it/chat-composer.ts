import type { Translation } from "@/i18n/i18n";
import type { chatComposerMessages } from "@/i18n/messages/chat-composer";

export default {
  placeholder: "Messaggio a ai-os…",
  tooManyImages: {
    one: "Al massimo {count} immagine per messaggio.",
    other: "Al massimo {count} immagini per messaggio.",
  },
  image: "Immagine",
  microphone: "Microfono: {error}",
  removeImage: "Rimuovi {name}",
  addImages: "Aggiungi immagini",
  addImagesHint: "Aggiungi immagini (oppure incollale o trascinale)",
  listening: "In ascolto… tocca il microfono per finire",
  stopDictating: "Ferma la dettatura",
  dictate: "Detta",
  stopAndInsert: "Ferma e metti il testo nel campo",
  stop: "Ferma",
  send: "Invia",
} satisfies Translation<typeof chatComposerMessages>;
