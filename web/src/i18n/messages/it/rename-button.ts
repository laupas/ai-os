import type { Translation } from "@/i18n/i18n";
import type { renameButtonMessages } from "@/i18n/messages/rename-button";

export default {
  hintDashes: "Lettere minuscole, cifre e trattini.",
  hintUnderscore: "Lettere minuscole, cifre, trattini e _.",
  renameAgent: "Rinomina questo agente",
  renameSkill: "Rinomina questa skill",
  renameConnector: "Rinomina questo connettore",
  renameWebhook: "Rinomina questo webhook",
  renameWorkflow: "Rinomina questo workflow",
  renameTrigger: "Rinomina questo trigger",
  renameKnowledge: "Rinomina questa raccolta",
  renameStorage: "Rinomina questo spazio di archiviazione",
  renameName: "Rinomina {name}",
  renamed: "Rinominato in {name}.",
  description: "Tutto ciò che vi fa riferimento per nome cambia con esso, in un solo commit.",
  newName: "Nuovo nome",
  changesWithIt: "Cambia con esso",
  nothingRefers: "Nient'altro vi fa riferimento.",
  onlyMentioned: "Solo menzionato nel testo, cambialo tu",
} satisfies Translation<typeof renameButtonMessages>;
