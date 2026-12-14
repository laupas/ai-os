import type { Translation } from "@/i18n/i18n";
import type { installedVersionMessages } from "@/i18n/messages/installed-version";

export default {
  aAgent: "un agente",
  aSkill: "una skill",
  aConnector: "un connettore",
  aTrigger: "un trigger",
  aWorkflow: "un workflow",
  notLinked: "Non installato dallo Store, ma anche {url} offre {kind} {id}. Collegalo allo Store per mostrare da dove viene e ricevere i suoi aggiornamenti.",
  alsoIn: "anche in {where}",
  fromStore: "Dallo Store: {url}",
  template: ", modello {name}",
  installed: ", installato {when} da {by}",
  copyOf: "da {name}",
  newer: "Nello Store c'è una versione più recente",
  available: "{version} disponibile",
} satisfies Translation<typeof installedVersionMessages>;
