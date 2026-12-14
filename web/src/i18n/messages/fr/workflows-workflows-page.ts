import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowsPageMessages } from "@/i18n/messages/workflows-workflows-page";

export default {
  on: "activé",
  off: "désactivé",
  title: "Workflows",
  description: "Des étapes qui se déroulent de la même façon à chaque fois : tours d'agent, webhooks, messages, questions, conditions et boucles. Une exécution agit au nom de la personne qui la démarre, avec ses autorisations.",
  newWorkflow: "Nouveau workflow",
  tabWorkflows: "Workflows",
  tabRuns: "Exécutions",
  noun: "workflows",
  sortLastRun: "Dernière exécution",
  states: "états",
  emptyEditor: "Pas encore de workflows. Créez-en un avec Nouveau workflow.",
  emptyViewer: "Aucun workflow ne vous est disponible.",
  steps: {
    one: "{count} étape",
    other: "{count} étapes",
  },
  run: "Exécuter",
  noRuns: "Pas encore d'exécutions.",
  startedBy: "par {by}, en tant que {user}",
} satisfies Translation<typeof workflowsWorkflowsPageMessages>;
