import type { Translation } from "@/i18n/i18n";
import type { workflowsRunViewMessages } from "@/i18n/messages/workflows-run-view";

export default {
  backTo: "Retour à {workflow}",
  description: "Démarré {when} par {by}, en tant que {user}. {summary}.",
  conversation: "Conversation",
  stop: "Arrêter",
  retryFailed: "Relancer les étapes échouées",
  runAgain: "Exécuter à nouveau",
  runAgainFromTitle: "Exécuter à nouveau à partir de {step} ?",
  runAgainFromBody: "Cette étape et toutes celles qui suivent s'exécutent à nouveau ; ce qui précède est conservé.",
  notRun: "Cette étape ne s'est pas exécutée.",
  inputs: "Entrées",
  result: "Résultat",
  workflowsItRan: "Workflows qu'il a exécutés",
  clickStep: "Cliquez sur une étape pour voir ce qu'elle a reçu et ce qu'elle a répondu.",
  attempt: "tentative {count}",
  fromHere: "À partir d'ici",
  given: "Reçu",
  answered: "Répondu",
  agentsTurn: "Le tour de l'agent",
  itsRun: "Son exécution",
} satisfies Translation<typeof workflowsRunViewMessages>;
