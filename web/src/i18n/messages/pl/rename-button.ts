import type { Translation } from "@/i18n/i18n";
import type { renameButtonMessages } from "@/i18n/messages/rename-button";

export default {
  hintDashes: "Małe litery, cyfry i myślniki.",
  hintUnderscore: "Małe litery, cyfry, myślniki i _.",
  renameAgent: "Zmień nazwę tego agenta",
  renameSkill: "Zmień nazwę tej umiejętności",
  renameConnector: "Zmień nazwę tego konektora",
  renameWebhook: "Zmień nazwę tego webhooka",
  renameWorkflow: "Zmień nazwę tego przepływu pracy",
  renameTrigger: "Zmień nazwę tego wyzwalacza",
  renameKnowledge: "Zmień nazwę tego zbioru",
  renameStorage: "Zmień nazwę tej przestrzeni na pliki",
  renameName: "Zmień nazwę {name}",
  renamed: "Zmieniono nazwę na {name}.",
  description: "Wszystko, co odwołuje się do tego po nazwie, zmienia się razem z tym, w jednym commicie.",
  newName: "Nowa nazwa",
  changesWithIt: "Zmienia się razem z tym",
  nothingRefers: "Nic innego się do tego nie odwołuje.",
  onlyMentioned: "Tylko wspomniane w tekście, zmień to sam",
} satisfies Translation<typeof renameButtonMessages>;
