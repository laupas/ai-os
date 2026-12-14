import type { Translation } from "@/i18n/i18n";
import type { workflowsRunViewMessages } from "@/i18n/messages/workflows-run-view";

export default {
  backTo: "Zurück zu {workflow}",
  description: "Gestartet {when} von {by}, als {user}. {summary}.",
  conversation: "Unterhaltung",
  stop: "Stoppen",
  retryFailed: "Fehlgeschlagene Schritte wiederholen",
  runAgain: "Nochmals ausführen",
  runAgainFromTitle: "Ab {step} nochmals ausführen?",
  runAgainFromBody: "Dieser Schritt und jeder Schritt danach laufen nochmals; was davor kam, bleibt.",
  notRun: "Dieser Schritt ist nicht gelaufen.",
  inputs: "Eingaben",
  result: "Ergebnis",
  workflowsItRan: "Workflows, die er ausgeführt hat",
  clickStep: "Klicke auf einen Schritt, um zu sehen, was er bekommen und was er geantwortet hat.",
  attempt: "Versuch {count}",
  fromHere: "Ab hier",
  given: "Bekommen",
  answered: "Geantwortet",
  agentsTurn: "Der Durchgang des Agenten",
  itsRun: "Sein Lauf",
} satisfies Translation<typeof workflowsRunViewMessages>;
