import type { Translation } from "@/i18n/i18n";
import type { skillsPageMessages } from "@/i18n/messages/skills-page";

export default {
  title: "Skill",
  description: "Istruzioni che un agente carica quando un compito le richiede. Quale agente può usare una skill si imposta sull'agente.",
  newSkill: "Nuova skill",
  noun: "skill",
  facetAgents: "agenti",
  unused: "non usata",
  empty: "Ancora nessuna skill.",
  usedBy: "Usata da {agents}",
  noAgentYet: "ancora nessun agente: concedila nella pagina di un agente",
  duplicateWhat: "skill",
  savedNextTurn: "Salvato. Vale dal prossimo turno.",
  created: "Creata. Ora concedila nella pagina di un agente.",
  deleteTitle: "Eliminare {name}?",
  deleteBody: "Gli agenti che ce l'hanno la perdono.",
  appliesNextTurn: "Vale dal prossimo turno.",
  nameHint: "Lettere minuscole, cifre e trattini.",
  whenToUse: "Quando usarla",
  whenToUseHint: "L'agente legge questo per decidere se caricare la skill, quindi di' quando si applica.",
  instructions: "Istruzioni",
  instructionsHint: "Markdown, caricato così come è scritto.",
} satisfies Translation<typeof skillsPageMessages>;
