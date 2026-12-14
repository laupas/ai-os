import type { Translation } from "@/i18n/i18n";
import type { audienceBadgeMessages } from "@/i18n/messages/audience-badge";

export default {
  kindAdmins: "nur Administratoren",
  kindEveryone: "alle",
  kindChosen: "gewählte Gruppen oder Teams",
  everyone: "alle",
  adminsOnly: "nur Admins",
  everyoneTitle: "Alle dürfen es nutzen.",
  adminsTitle: "Nur Administratoren dürfen es nutzen.",
  chosenTitle: "Administratoren und {names}.",
} satisfies Translation<typeof audienceBadgeMessages>;
