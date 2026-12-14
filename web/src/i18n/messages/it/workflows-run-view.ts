import type { Translation } from "@/i18n/i18n";
import type { workflowsRunViewMessages } from "@/i18n/messages/workflows-run-view";

export default {
  backTo: "Torna a {workflow}",
  description: "Avviato {when} da {by}, come {user}. {summary}.",
  conversation: "Conversazione",
  stop: "Ferma",
  retryFailed: "Riprova i passi non riusciti",
  runAgain: "Esegui di nuovo",
  runAgainFromTitle: "Eseguire di nuovo da {step}?",
  runAgainFromBody: "Questo passo e tutti quelli successivi vengono eseguiti di nuovo; ciò che c'era prima resta.",
  notRun: "Questo passo non è stato eseguito.",
  inputs: "Input",
  result: "Risultato",
  workflowsItRan: "Workflow che ha eseguito",
  clickStep: "Clicca su un passo per vedere cosa ha ricevuto e cosa ha risposto.",
  attempt: "tentativo {count}",
  fromHere: "Da qui",
  given: "Ricevuto",
  answered: "Risposto",
  agentsTurn: "Il turno dell'agente",
  itsRun: "La sua esecuzione",
} satisfies Translation<typeof workflowsRunViewMessages>;
