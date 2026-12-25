import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Immagine inviata con il messaggio",
  image: "Immagine",
  openInNewTab: "Apri in una nuova scheda",
  download: "Scarica",
  previewCut: "Sono mostrate solo le prime righe e colonne. Scarica il file per vederlo tutto.",
  emptySheet: "Foglio vuoto",
  noPreview: "Nessuna anteprima per questo file.",
  working: "Al lavoro…",
  steps: {
    one: "{count} passo",
    other: "{count} passi",
  },
  stop: "Ferma",
  asks: "ai-os chiede {context}",
  copy: "Copia",
  copyFailed: "Impossibile copiare negli appunti.",
  speak: "Leggi ad alta voce",
  stopSpeaking: "Ferma",
} satisfies Translation<typeof chatMessageViewsMessages>;
