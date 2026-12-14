import type { Translation } from "@/i18n/i18n";
import type { workflowsWorkflowsPageMessages } from "@/i18n/messages/workflows-workflows-page";

export default {
  on: "włączony",
  off: "wyłączony",
  title: "Przepływy pracy",
  description: "Kroki, które za każdym razem przebiegają tak samo: tury agentów, webhooki, wiadomości, pytania, warunki i pętle. Uruchomienie działa jako osoba, która je rozpoczęła, z jej uprawnieniami.",
  newWorkflow: "Nowy przepływ pracy",
  tabWorkflows: "Przepływy pracy",
  tabRuns: "Uruchomienia",
  noun: "przepływów pracy",
  sortLastRun: "Ostatnie uruchomienie",
  states: "stany",
  emptyEditor: "Brak przepływów pracy. Utwórz jeden przyciskiem Nowy przepływ pracy.",
  emptyViewer: "Żaden przepływ pracy nie jest dla Ciebie dostępny.",
  steps: {
    one: "{count} krok",
    few: "{count} kroki",
    many: "{count} kroków",
    other: "{count} kroku",
  },
  run: "Uruchom",
  noRuns: "Brak uruchomień.",
  startedBy: "przez {by}, jako {user}",
} satisfies Translation<typeof workflowsWorkflowsPageMessages>;
