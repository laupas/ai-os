import type { Translation } from "@/i18n/i18n";
import type { chatImageFilesMessages } from "@/i18n/messages/chat-image-files";

export default {
  cannotPrepare: "dieser Browser kann keine Bilder vorbereiten",
  cannotRead: "das Bild konnte nicht gelesen werden",
  defaultName: "Bild",
} satisfies Translation<typeof chatImageFilesMessages>;
