import type { Translation } from "@/i18n/i18n";
import type { skillsPageMessages } from "@/i18n/messages/skills-page";

export default {
  title: "Skills",
  description: "Anweisungen, die ein Agent lädt, wenn eine Aufgabe sie verlangt. Welcher Agent einen Skill nutzen darf, wird beim Agenten festgelegt.",
  newSkill: "Neuer Skill",
  noun: "Skills",
  facetAgents: "Agenten",
  unused: "unbenutzt",
  empty: "Noch keine Skills.",
  usedBy: "Genutzt von {agents}",
  noAgentYet: "noch keinem Agenten: erlaube ihn auf der Seite eines Agenten",
  duplicateWhat: "Skill",
  savedNextTurn: "Gespeichert. Gilt ab dem nächsten Durchgang.",
  created: "Erstellt. Erlaube ihn jetzt auf der Seite eines Agenten.",
  deleteTitle: "{name} löschen?",
  deleteBody: "Agenten, die ihn haben, verlieren ihn.",
  appliesNextTurn: "Gilt ab dem nächsten Durchgang.",
  nameHint: "Kleinbuchstaben, Ziffern und Bindestriche.",
  whenToUse: "Wann er zu verwenden ist",
  whenToUseHint: "Der Agent liest dies, um zu entscheiden, ob er den Skill lädt. Sag also, wann er gilt.",
  instructions: "Anweisungen",
  instructionsHint: "Markdown, so geladen, wie es geschrieben ist.",
} satisfies Translation<typeof skillsPageMessages>;
