import type { Translation } from "@/i18n/i18n";
import type { chatImageFilesMessages } from "@/i18n/messages/chat-image-files";

export default {
  cannotPrepare: "ta przeglądarka nie potrafi przygotować obrazów",
  cannotRead: "nie udało się odczytać obrazu",
  defaultName: "obraz",
} satisfies Translation<typeof chatImageFilesMessages>;
