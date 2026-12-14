import type { Translation } from "@/i18n/i18n";
import type { chatComposerMessages } from "@/i18n/messages/chat-composer";

export default {
  placeholder: "Message à ai-os…",
  tooManyImages: {
    one: "Au plus {count} image par message.",
    other: "Au plus {count} images par message.",
  },
  image: "Image",
  microphone: "Microphone : {error}",
  removeImage: "Retirer {name}",
  addImages: "Ajouter des images",
  addImagesHint: "Ajouter des images (ou les coller ou les déposer)",
  listening: "À l'écoute… touchez le micro pour terminer",
  stopDictating: "Arrêter la dictée",
  dictate: "Dicter",
  stopAndInsert: "Arrêter et mettre le texte dans le champ",
  stop: "Arrêter",
  send: "Envoyer",
} satisfies Translation<typeof chatComposerMessages>;
