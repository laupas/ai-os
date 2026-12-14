import type { Translation } from "@/i18n/i18n";
import type { saveBarMessages } from "@/i18n/messages/save-bar";

export default {
  unsaved: "Niezapisane zmiany",
  discard: "Odrzuć",
} satisfies Translation<typeof saveBarMessages>;
