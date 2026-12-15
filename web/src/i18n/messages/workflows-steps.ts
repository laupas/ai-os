import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-steps.ts. */
export const workflowsStepsMessages = defineMessages("workflows-steps", {
  kindAgent: "Agent",
  kindWebhook: "Webhook",
  kindSendMessage: "Message",
  kindApprove: "Approve",
  kindIf: "If",
  kindForeach: "For each",
  kindWorkflow: "Workflow",
  summaryWebhook: "post to {webhook}",
  summaryMessage: "to {to} via {via}",
  summaryIf: "if {condition}",
  summaryForeach: "each {item} in {list}",
  summaryWorkflow: "run {workflow}",
  followsItself: "A step cannot follow itself.",
  noSuchStep: "No such step.",
  makesLoop: "That would make a loop.",
  summaryMessageTo: "to {to}",
});
