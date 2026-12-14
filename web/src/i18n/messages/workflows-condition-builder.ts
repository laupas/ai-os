import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-condition-builder.ts. */
export const workflowsConditionBuilderMessages = defineMessages("workflows-condition-builder", {
  expressionHint: "An expression; true runs then, false runs else.",
  builder: "Builder",
  and: "and",
  or: "or",
  leftPlaceholder: "pick a value, e.g. steps.agent.output",
  choose: "choose…",
  value: "value",
  example: "Example: {example}",
  condition: "Condition",
  expression: "Expression",
});
