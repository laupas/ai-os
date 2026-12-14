import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-workflows-page.ts. */
export const workflowsWorkflowsPageMessages = defineMessages("workflows-workflows-page", {
  on: "on",
  off: "off",
  title: "Workflows",
  description: "Steps that run the same way every time: agent turns, webhooks, messages, questions, conditions and loops. A run acts as whoever starts it, with their rights.",
  newWorkflow: "New workflow",
  tabWorkflows: "Workflows",
  tabRuns: "Runs",
  noun: "workflows",
  sortLastRun: "Last run",
  states: "states",
  emptyEditor: "No workflows yet. Make one with New workflow.",
  emptyViewer: "No workflow is available to you.",
  steps: {
    one: "{count} step",
    other: "{count} steps",
  },
  run: "Run",
  noRuns: "No runs yet.",
  startedBy: "by {by}, as {user}",
});
