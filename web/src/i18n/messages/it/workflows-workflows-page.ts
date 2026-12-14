import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowsPageMessages } from "@/i18n/messages/workflows-workflows-page";

export default {
  on: "attivo",
  off: "disattivo",
  title: "Workflow",
  description: "Passi che si svolgono ogni volta allo stesso modo: turni degli agenti, webhook, messaggi, domande, condizioni e cicli. Un'esecuzione agisce come chi la avvia, con i suoi permessi.",
  newWorkflow: "Nuovo workflow",
  tabWorkflows: "Workflow",
  tabRuns: "Esecuzioni",
  noun: "workflow",
  sortLastRun: "Ultima esecuzione",
  states: "stati",
  emptyEditor: "Ancora nessun workflow. Creane uno con Nuovo workflow.",
  emptyViewer: "Nessun workflow è disponibile per te.",
  steps: {
    one: "{count} passo",
    other: "{count} passi",
  },
  run: "Esegui",
  noRuns: "Ancora nessuna esecuzione.",
  startedBy: "da {by}, come {user}",
} satisfies Translation<typeof workflowsWorkflowsPageMessages>;
