import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-run-status-badge.ts. */
export const workflowsRunStatusBadgeMessages = defineMessages("workflows-run-status-badge", {
  running: "running",
  waiting: "waiting for an answer",
  done: "done",
  failed: "failed",
  cancelled: "stopped",
  skipped: "skipped",
  stepRunning: "running",
  stepWaiting: "waiting",
  stepDone: "done",
  stepFailed: "failed",
  summary: {
    one: "{count} step · {took}",
    other: "{count} steps · {took}",
  },
  summarySoFar: {
    one: "{count} step · {took} so far",
    other: "{count} steps · {took} so far",
  },
});
