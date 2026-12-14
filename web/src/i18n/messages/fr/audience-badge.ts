import type { Translation } from "@/i18n/i18n";
import type { audienceBadgeMessages } from "@/i18n/messages/audience-badge";

export default {
  kindAdmins: "administrateurs seulement",
  kindEveryone: "tout le monde",
  kindChosen: "groupes ou équipes choisis",
  everyone: "tout le monde",
  adminsOnly: "admins seulement",
  everyoneTitle: "Tout le monde peut l'utiliser.",
  adminsTitle: "Seuls les administrateurs peuvent l'utiliser.",
  chosenTitle: "Les administrateurs et {names}.",
} satisfies Translation<typeof audienceBadgeMessages>;
