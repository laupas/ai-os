import type { Translation } from "@/i18n/i18n";
import type { chatImageFilesMessages } from "@/i18n/messages/chat-image-files";

export default {
  cannotPrepare: "questo browser non può preparare immagini",
  cannotRead: "impossibile leggere l'immagine",
  defaultName: "immagine",
} satisfies Translation<typeof chatImageFilesMessages>;
