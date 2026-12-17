import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/rename-button.ts. */
export const renameButtonMessages = defineMessages("rename-button", {
  hintDashes: "Lower-case letters, digits and dashes.",
  hintUnderscore: "Lower-case letters, digits, dashes and _.",
  renameAgent: "Rename this agent",
  renameSkill: "Rename this skill",
  renameConnector: "Rename this connector",
  renameWebhook: "Rename this webhook",
  renameWorkflow: "Rename this workflow",
  renameTrigger: "Rename this trigger",
  renameKnowledge: "Rename this collection",
  renameStorage: "Rename this storage",
  renameName: "Rename {name}",
  renamed: "Renamed to {name}.",
  description: "Everything that refers to it by name changes with it, in one commit.",
  newName: "New name",
  changesWithIt: "Changes with it",
  nothingRefers: "Nothing else refers to it.",
  onlyMentioned: "Only mentioned in text, change it yourself",
});
