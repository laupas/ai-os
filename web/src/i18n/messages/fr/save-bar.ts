import type { Translation } from "@/i18n/i18n";
import type { saveBarMessages } from "@/i18n/messages/save-bar";

export default {
  unsaved: "Modifications non enregistrées",
  discard: "Annuler les modifications",
} satisfies Translation<typeof saveBarMessages>;
