import type { Translation } from "@/i18n/i18n";
import type { skillsPageMessages } from "@/i18n/messages/skills-page";

export default {
  title: "Compétences",
  description: "Des instructions qu'un agent charge quand une tâche les demande. Quel agent peut utiliser une compétence se règle sur l'agent.",
  newSkill: "Nouvelle compétence",
  noun: "compétences",
  facetAgents: "agents",
  unused: "inutilisée",
  empty: "Pas encore de compétences.",
  usedBy: "Utilisée par {agents}",
  noAgentYet: "aucun agent pour l'instant : accordez-la sur la page d'un agent",
  duplicateWhat: "compétence",
  savedNextTurn: "Enregistré. S'applique au prochain tour.",
  created: "Créée. Accordez-la maintenant sur la page d'un agent.",
  deleteTitle: "Supprimer {name} ?",
  deleteBody: "Les agents qui l'ont la perdent.",
  appliesNextTurn: "S'applique au prochain tour.",
  nameHint: "Lettres minuscules, chiffres et tirets.",
  whenToUse: "Quand l'utiliser",
  whenToUseHint: "L'agent lit ceci pour décider s'il charge la compétence : dites quand elle s'applique.",
  instructions: "Instructions",
  instructionsHint: "Markdown, chargé tel qu'écrit.",
} satisfies Translation<typeof skillsPageMessages>;
