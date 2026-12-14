import type { Translation } from "@/i18n/i18n";
import type { workflowsRunViewMessages } from "@/i18n/messages/workflows-run-view";

export default {
  backTo: "Wróć do {workflow}",
  description: "Uruchomiony {when} przez {by}, jako {user}. {summary}.",
  conversation: "Rozmowa",
  stop: "Zatrzymaj",
  retryFailed: "Ponów nieudane kroki",
  runAgain: "Uruchom ponownie",
  runAgainFromTitle: "Uruchomić ponownie od {step}?",
  runAgainFromBody: "Ten krok i każdy kolejny zostaną uruchomione ponownie; to, co było wcześniej, zostaje.",
  notRun: "Ten krok nie został uruchomiony.",
  inputs: "Dane wejściowe",
  result: "Wynik",
  workflowsItRan: "Uruchomione przepływy pracy",
  clickStep: "Kliknij krok, aby zobaczyć, co otrzymał i co odpowiedział.",
  attempt: "próba {count}",
  fromHere: "Od tego miejsca",
  given: "Otrzymane",
  answered: "Odpowiedź",
  agentsTurn: "Tura agenta",
  itsRun: "Jego uruchomienie",
} satisfies Translation<typeof workflowsRunViewMessages>;
