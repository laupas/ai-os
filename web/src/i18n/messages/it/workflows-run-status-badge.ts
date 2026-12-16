import type { Translation } from "@/i18n/i18n";
import type { workflowsRunStatusBadgeMessages } from "@/i18n/messages/workflows-run-status-badge";

export default {
  running: "in corso",
  waiting: "in attesa di una risposta",
  done: "completato",
  failed: "non riuscito",
  cancelled: "fermato",
  skipped: "saltato",
  stepRunning: "in corso",
  stepWaiting: "in attesa",
  stepDone: "completato",
  stepFailed: "non riuscito",
  summary: {
    one: "{count} passo · {took}",
    other: "{count} passi · {took}",
  },
  summarySoFar: {
    one: "{count} passo · {took} finora",
    other: "{count} passi · {took} finora",
  },
} satisfies Translation<typeof workflowsRunStatusBadgeMessages>;
