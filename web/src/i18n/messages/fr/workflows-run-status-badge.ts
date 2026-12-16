import type { Translation } from "@/i18n/i18n";
import type { workflowsRunStatusBadgeMessages } from "@/i18n/messages/workflows-run-status-badge";

export default {
  running: "en cours",
  waiting: "en attente d'une réponse",
  done: "terminé",
  failed: "échoué",
  cancelled: "arrêté",
  skipped: "ignoré",
  stepRunning: "en cours",
  stepWaiting: "en attente",
  stepDone: "terminé",
  stepFailed: "échoué",
  summary: {
    one: "{count} étape · {took}",
    other: "{count} étapes · {took}",
  },
  summarySoFar: {
    one: "{count} étape · {took} jusqu'ici",
    other: "{count} étapes · {took} jusqu'ici",
  },
} satisfies Translation<typeof workflowsRunStatusBadgeMessages>;
