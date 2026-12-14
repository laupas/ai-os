import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/icons-card.ts. */
export const iconsCardMessages = defineMessages("icons-card", {
  title: "Icons",
  description: "The emoji in front of the messages ai-os writes itself, on Slack and Teams. Applies at once.",
  hint: "A Slack shortcode without the colons, such as sparkles or robot_face; empty keeps the default, off leaves the icon out. On the right is what Teams shows; a red ? is a name Teams cannot show (a Slack workspace's own emoji: map it under channels.teams.emoji in aios.yaml).",
  saved: "Icons saved and committed. They apply at once.",
  unknown: "Not a standard emoji: Teams shows the shortcode as text",
  show: "Show the icon for {label}",
  shortcode: "Shortcode for {label}",
  started: "ai-os has started",
  trigger: "Trigger run",
  webhook: "Trigger run by a webhook",
  workflow: "Workflow run",
  backgroundAgent: "Agent started by another agent",
  updateAvailable: "New ai-os version available",
  storeUpdated: "Store: updated automatically",
  storeFailed: "Store: update failed",
  storeAvailable: "Store: newer versions",
  approval: "Question or approval",
  working: "Working",
  done: "Done",
  voice: "Voice note transcript",
});
