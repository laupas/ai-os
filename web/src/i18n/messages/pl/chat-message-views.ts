import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Obraz wysłany z wiadomością",
  image: "Obraz",
  openInNewTab: "Otwórz w nowej karcie",
  download: "Pobierz",
  previewCut: "Pokazano tylko pierwsze wiersze i kolumny. Pobierz plik, aby zobaczyć całość.",
  emptySheet: "Pusty arkusz",
  noPreview: "Brak podglądu tego pliku.",
  working: "Pracuje…",
  steps: {
    one: "{count} krok",
    few: "{count} kroki",
    many: "{count} kroków",
    other: "{count} kroku",
  },
  stop: "Zatrzymaj",
  asks: "ai-os pyta {context}",
  copy: "Kopiuj",
  copyFailed: "Nie udało się skopiować do schowka.",
  speak: "Przeczytaj na głos",
  stopSpeaking: "Zatrzymaj",
} satisfies Translation<typeof chatMessageViewsMessages>;
