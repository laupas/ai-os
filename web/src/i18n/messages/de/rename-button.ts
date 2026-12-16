import type { Translation } from "@/i18n/i18n";
import type { renameButtonMessages } from "@/i18n/messages/rename-button";

export default {
  hintDashes: "Kleinbuchstaben, Ziffern und Bindestriche.",
  hintUnderscore: "Kleinbuchstaben, Ziffern, Bindestriche und _.",
  renameAgent: "Diesen Agenten umbenennen",
  renameSkill: "Diesen Skill umbenennen",
  renameConnector: "Diesen Connector umbenennen",
  renameWebhook: "Diesen Webhook umbenennen",
  renameWorkflow: "Diesen Workflow umbenennen",
  renameTrigger: "Diesen Trigger umbenennen",
  renameKnowledge: "Diese Sammlung umbenennen",
  renameStorage: "Diese Ablage umbenennen",
  renameName: "{name} umbenennen",
  renamed: "Umbenannt in {name}.",
  description: "Alles, was es beim Namen nennt, ändert sich mit, in einem Commit.",
  newName: "Neuer Name",
  changesWithIt: "Ändert sich mit",
  nothingRefers: "Nichts anderes verweist darauf.",
  onlyMentioned: "Nur im Text erwähnt, selbst ändern",
} satisfies Translation<typeof renameButtonMessages>;
