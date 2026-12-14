import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Mit der Nachricht gesendetes Bild",
  image: "Bild",
  openInNewTab: "In neuem Tab öffnen",
  download: "Herunterladen",
  working: "Arbeitet…",
  steps: {
    one: "{count} Schritt",
    other: "{count} Schritte",
  },
  stop: "Stopp",
  asks: "ai-os fragt {context}",
} satisfies Translation<typeof chatMessageViewsMessages>;
