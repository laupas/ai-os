import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/settings-mail.ts. */
export const settingsMailMessages = defineMessages("settings-mail", {
  held: "Held mail",
  heldHint: "Mail ai-os did not take: from an unknown address, or failing the authentication check. It is never answered.",
  noHeld: "No held mail.",
  release: "Release",
  releaseHint: "Hand it to an agent anyway. Add the sender's address to a user first.",
  released: "Released. If the sender is still unknown it stays held.",
  deleteTitle: "Delete this mail?",
  deleteBody: "It cannot be got back.",
  unknown_sender: "unknown sender",
  not_authenticated: "not authenticated",
  malformed: "unreadable",
  no_route: "no route",
});
