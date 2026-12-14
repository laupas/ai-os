import type { Translation } from "@/i18n/i18n";
import type { chatImageFilesMessages } from "@/i18n/messages/chat-image-files";

export default {
  cannotPrepare: "ce navigateur ne peut pas préparer d'images",
  cannotRead: "impossible de lire l'image",
  defaultName: "image",
} satisfies Translation<typeof chatImageFilesMessages>;
