import type { Translation } from "@/i18n/i18n";
import type { audienceBadgeMessages } from "@/i18n/messages/audience-badge";

export default {
  kindAdmins: "tylko administratorzy",
  kindEveryone: "wszyscy",
  kindChosen: "wybrane grupy lub zespoły",
  everyone: "wszyscy",
  adminsOnly: "tylko admini",
  everyoneTitle: "Każdy może z tego korzystać.",
  adminsTitle: "Tylko administratorzy mogą z tego korzystać.",
  chosenTitle: "Administratorzy oraz {names}.",
} satisfies Translation<typeof audienceBadgeMessages>;
