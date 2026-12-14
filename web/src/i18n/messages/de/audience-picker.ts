import type { Translation } from "@/i18n/i18n";
import type { audiencePickerMessages } from "@/i18n/messages/audience-picker";

export default {
  adminsOnly: "Nur Administratoren",
  chosen: "Gewählte Gruppen oder Teams",
  searchPlaceholder: "Gruppen und Teams suchen",
  groups: "Gruppen",
  teams: "Teams",
  noneToChoose: "Keine Gruppen oder Teams zur Auswahl: Erstelle sie unter Einstellungen, Gruppen oder Teams.",
  hint: "Wer nicht dabei ist, sieht {what} gar nicht, weder im Chat noch in einem Trigger. Administratoren immer. Nichts gewählt heisst nur Administratoren.",
} satisfies Translation<typeof audiencePickerMessages>;
