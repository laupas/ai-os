import type { Translation } from "@/i18n/i18n";
import type { audienceBadgeMessages } from "@/i18n/messages/audience-badge";

export default {
  kindAdmins: "solo amministratori",
  kindEveryone: "tutti",
  kindChosen: "gruppi o team scelti",
  everyone: "tutti",
  adminsOnly: "solo admin",
  everyoneTitle: "Tutti possono usarlo.",
  adminsTitle: "Solo gli amministratori possono usarlo.",
  chosenTitle: "Gli amministratori e {names}.",
} satisfies Translation<typeof audienceBadgeMessages>;
