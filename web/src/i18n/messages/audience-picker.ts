import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/audience-picker.ts. */
export const audiencePickerMessages = defineMessages("audience-picker", {
  adminsOnly: "Administrators only",
  chosen: "Chosen groups or teams",
  searchPlaceholder: "Search groups and teams",
  groups: "Groups",
  teams: "Teams",
  noneToChoose: "No groups or teams to choose: make them under Settings, Groups or Teams.",
  hint: "Whoever is not included does not see {what} at all, in chat or in a trigger. Administrators always do. Nothing chosen means administrators only.",
});
