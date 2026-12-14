import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/history-button.ts. */
export const historyButtonMessages = defineMessages("history-button", {
  title: "History of {label}",
  description: "Every save is a commit; restoring makes a new one.",
  noHistory: "No history yet.",
  restoreTitle: "Restore this version?",
  restoreBody: "It becomes the current version, as of {when}. Nothing is lost: the version it replaces stays in the history.",
  restored: "Restored. Applies to the next turn.",
  restoreVersion: "Restore this version",
  noChange: "No change in this file.",
});
