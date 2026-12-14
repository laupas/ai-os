import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowsPageMessages } from "@/i18n/messages/workflows-workflows-page";

export default {
  on: "an",
  off: "aus",
  title: "Workflows",
  description: "Schritte, die jedes Mal gleich ablaufen: Durchgänge von Agenten, Webhooks, Nachrichten, Fragen, Bedingungen und Schleifen. Ein Lauf handelt als die Person, die ihn startet, mit deren Berechtigungen.",
  newWorkflow: "Neuer Workflow",
  tabWorkflows: "Workflows",
  tabRuns: "Läufe",
  noun: "Workflows",
  sortLastRun: "Letzter Lauf",
  states: "Zustände",
  emptyEditor: "Noch keine Workflows. Erstelle einen mit Neuer Workflow.",
  emptyViewer: "Dir steht kein Workflow zur Verfügung.",
  steps: {
    one: "{count} Schritt",
    other: "{count} Schritte",
  },
  run: "Ausführen",
  noRuns: "Noch keine Läufe.",
  startedBy: "von {by}, als {user}",
} satisfies Translation<typeof workflowsWorkflowsPageMessages>;
