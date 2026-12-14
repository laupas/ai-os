import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/audience-badge.ts. */
export const audienceBadgeMessages = defineMessages("audience-badge", {
  kindAdmins: "administrators only",
  kindEveryone: "everyone",
  kindChosen: "chosen groups or teams",
  everyone: "everyone",
  adminsOnly: "admins only",
  everyoneTitle: "Everyone may use it.",
  adminsTitle: "Only administrators may use it.",
  chosenTitle: "Administrators and {names}.",
});
