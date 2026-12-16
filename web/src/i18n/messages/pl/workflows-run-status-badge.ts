import type { Translation } from "@/i18n/i18n";
import type { workflowsRunStatusBadgeMessages } from "@/i18n/messages/workflows-run-status-badge";

export default {
  running: "trwa",
  waiting: "czeka na odpowiedź",
  done: "gotowe",
  failed: "nieudane",
  cancelled: "zatrzymane",
  skipped: "pominięte",
  stepRunning: "trwa",
  stepWaiting: "czeka",
  stepDone: "gotowe",
  stepFailed: "nieudane",
  summary: {
    one: "{count} krok · {took}",
    few: "{count} kroki · {took}",
    many: "{count} kroków · {took}",
    other: "{count} kroku · {took}",
  },
  summarySoFar: {
    one: "{count} krok · {took} do tej pory",
    few: "{count} kroki · {took} do tej pory",
    many: "{count} kroków · {took} do tej pory",
    other: "{count} kroku · {took} do tej pory",
  },
} satisfies Translation<typeof workflowsRunStatusBadgeMessages>;
