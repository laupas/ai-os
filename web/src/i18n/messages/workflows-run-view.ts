import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-run-view.ts. */
export const workflowsRunViewMessages = defineMessages("workflows-run-view", {
  backTo: "Back to {workflow}",
  description: "Started {when} by {by}, as {user}. {summary}.",
  conversation: "Conversation",
  stop: "Stop",
  retryFailed: "Retry failed steps",
  runAgain: "Run again",
  runAgainFromTitle: "Run again from {step}?",
  runAgainFromBody: "This step and every step after it run again; what came before is kept.",
  notRun: "This step has not run.",
  inputs: "Inputs",
  result: "Result",
  workflowsItRan: "Workflows it ran",
  clickStep: "Click a step to see what it was given and what it answered.",
  attempt: "attempt {count}",
  fromHere: "From here",
  given: "Given",
  answered: "Answered",
  agentsTurn: "The agent's turn",
  itsRun: "Its run",
});
