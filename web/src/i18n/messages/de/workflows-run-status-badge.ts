import type { Translation } from "@/i18n/i18n";
import type { workflowsRunStatusBadgeMessages } from "@/i18n/messages/workflows-run-status-badge";

export default {
  running: "läuft",
  waiting: "wartet auf eine Antwort",
  done: "fertig",
  failed: "fehlgeschlagen",
  cancelled: "gestoppt",
  skipped: "übersprungen",
  stepRunning: "läuft",
  stepWaiting: "wartet",
  stepDone: "fertig",
  stepFailed: "fehlgeschlagen",
  summary: {
    one: "{count} Schritt · {took}",
    other: "{count} Schritte · {took}",
  },
  summarySoFar: {
    one: "{count} Schritt · bisher {took}",
    other: "{count} Schritte · bisher {took}",
  },
} satisfies Translation<typeof workflowsRunStatusBadgeMessages>;
