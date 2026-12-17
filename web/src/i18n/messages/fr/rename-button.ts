import type { Translation } from "@/i18n/i18n";
import type { renameButtonMessages } from "@/i18n/messages/rename-button";

export default {
  hintDashes: "Minuscules, chiffres et tirets.",
  hintUnderscore: "Minuscules, chiffres, tirets et _.",
  renameAgent: "Renommer cet agent",
  renameSkill: "Renommer cette compétence",
  renameConnector: "Renommer ce connecteur",
  renameWebhook: "Renommer ce webhook",
  renameWorkflow: "Renommer ce workflow",
  renameTrigger: "Renommer ce déclencheur",
  renameKnowledge: "Renommer cette collection",
  renameStorage: "Renommer cet espace de stockage",
  renameName: "Renommer {name}",
  renamed: "Renommé en {name}.",
  description: "Tout ce qui y fait référence par son nom change avec lui, en un seul commit.",
  newName: "Nouveau nom",
  changesWithIt: "Change avec lui",
  nothingRefers: "Rien d'autre n'y fait référence.",
  onlyMentioned: "Seulement mentionné dans du texte, à modifier vous-même",
} satisfies Translation<typeof renameButtonMessages>;
