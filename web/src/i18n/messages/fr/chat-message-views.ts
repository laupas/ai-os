import type { Translation } from "@/i18n/i18n";
import type { chatMessageViewsMessages } from "@/i18n/messages/chat-message-views";

export default {
  imageAlt: "Image envoyée avec le message",
  image: "Image",
  openInNewTab: "Ouvrir dans un nouvel onglet",
  download: "Télécharger",
  previewCut: "Seules les premières lignes et colonnes sont affichées. Téléchargez le fichier pour tout voir.",
  emptySheet: "Feuille vide",
  noPreview: "Pas d’aperçu pour ce fichier.",
  working: "En cours…",
  steps: {
    one: "{count} étape",
    other: "{count} étapes",
  },
  stop: "Arrêter",
  asks: "ai-os demande {context}",
  copy: "Copier",
  copyFailed: "Impossible de copier dans le presse-papiers.",
  speak: "Lire à voix haute",
  stopSpeaking: "Arrêter",
} satisfies Translation<typeof chatMessageViewsMessages>;
