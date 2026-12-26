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
  addFiles: "Joindre des fichiers",
  addFilesHint: "Joindre des images, des PDF, des fichiers Office ou texte comme du code ou du YAML (ou les coller ou les déposer n'importe où)",
  dropFiles: "Déposez des images, des PDF, des fichiers Office ou texte pour les joindre",
  dropImages: "Déposez des images pour les joindre",
  notSupported: "Seuls les images, les PDF, les fichiers Word, Excel et PowerPoint (.docx, .xlsx, .pptx) et les fichiers texte (code, YAML, CSV, …) peuvent être joints : {names}",
  notAnImage: "Seules des images peuvent être jointes ici : {names}",
  tooManyFiles: {
    one: "Au plus {count} fichier par message.",
    other: "Au plus {count} fichiers par message.",
  },
  fileTooLarge: "{name} dépasse {size} Mo.",
  filesTooLarge: "{name} ne tient plus : les fichiers d'un message sont trop volumineux ensemble.",
  listening: "À l'écoute… touchez le micro pour terminer",
  stopDictating: "Arrêter la dictée",
  dictate: "Dicter",
  stopAndInsert: "Arrêter et mettre le texte dans le champ",
  stop: "Arrêter",
  send: "Envoyer",
  talk: "Mode vocal",
} satisfies Translation<typeof chatComposerMessages>;
