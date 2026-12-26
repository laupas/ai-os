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
  addFiles: "Allega file",
  addFilesHint: "Allega immagini, PDF, file Office o di testo come codice o YAML (oppure incollali o trascinali ovunque)",
  dropFiles: "Rilascia immagini, PDF, file Office o di testo per allegarli",
  dropImages: "Rilascia immagini per allegarle",
  notSupported: "Si possono allegare solo immagini, PDF, file Word, Excel e PowerPoint (.docx, .xlsx, .pptx) e file di testo (codice, YAML, CSV, …): {names}",
  notAnImage: "Qui si possono allegare solo immagini: {names}",
  tooManyFiles: {
    one: "Al massimo {count} file per messaggio.",
    other: "Al massimo {count} file per messaggio.",
  },
  fileTooLarge: "{name} supera i {size} MB.",
  filesTooLarge: "{name} non ci sta: i file di un messaggio sono troppo grandi insieme.",
  listening: "In ascolto… tocca il microfono per finire",
  stopDictating: "Ferma la dettatura",
  dictate: "Detta",
  stopAndInsert: "Ferma e metti il testo nel campo",
  stop: "Ferma",
  send: "Invia",
  talk: "Modalità vocale",
} satisfies Translation<typeof chatComposerMessages>;
