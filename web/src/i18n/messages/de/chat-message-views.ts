import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Mit der Nachricht gesendetes Bild",
  image: "Bild",
  openInNewTab: "In neuem Tab öffnen",
  download: "Herunterladen",
  previewCut: "Nur die ersten Zeilen und Spalten werden gezeigt. Für alles die Datei herunterladen.",
  emptySheet: "Leeres Blatt",
  noPreview: "Für diese Datei gibt es keine Vorschau.",
  working: "Arbeitet…",
  steps: {
    one: "{count} Schritt",
    other: "{count} Schritte",
  },
  stop: "Stopp",
  asks: "ai-os fragt {context}",
  copy: "Kopieren",
  copyFailed: "Konnte nicht in die Zwischenablage kopieren.",
  speak: "Vorlesen",
  stopSpeaking: "Stopp",
} satisfies Translation<typeof chatMessageViewsMessages>;
