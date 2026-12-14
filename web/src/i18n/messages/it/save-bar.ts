import type { Translation } from "@/i18n/i18n";
import type { saveBarMessages } from "@/i18n/messages/save-bar";

export default {
  unsaved: "Modifiche non salvate",
  discard: "Scarta",
} satisfies Translation<typeof saveBarMessages>;
