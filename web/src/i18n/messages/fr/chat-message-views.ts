import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Image envoyée avec le message",
  image: "Image",
  openInNewTab: "Ouvrir dans un nouvel onglet",
  download: "Télécharger",
  working: "En cours…",
  steps: {
    one: "{count} étape",
    other: "{count} étapes",
  },
  stop: "Arrêter",
  asks: "ai-os demande {context}",
} satisfies Translation<typeof chatMessageViewsMessages>;
