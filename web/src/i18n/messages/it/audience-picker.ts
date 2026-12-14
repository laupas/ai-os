import type { Translation } from "@/i18n/i18n";
import type { audiencePickerMessages } from "@/i18n/messages/audience-picker";

export default {
  adminsOnly: "Solo amministratori",
  chosen: "Gruppi o team scelti",
  searchPlaceholder: "Cerca gruppi e team",
  groups: "Gruppi",
  teams: "Team",
  noneToChoose: "Nessun gruppo o team da scegliere: creali in Impostazioni, Gruppi o Team.",
  hint: "Chi non è incluso non vede affatto {what}, né in chat né in un trigger. Gli amministratori sì, sempre. Nessuna scelta significa solo amministratori.",
} satisfies Translation<typeof audiencePickerMessages>;
