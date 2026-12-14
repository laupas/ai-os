import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionBuilderMessages } from "@/i18n/messages/workflows-condition-builder";

export default {
  expressionHint: "Une expression ; true exécute alors, false exécute sinon.",
  builder: "Assistant",
  and: "et",
  or: "ou",
  leftPlaceholder: "choisissez une valeur, p. ex. steps.agent.output",
  choose: "choisir…",
  value: "valeur",
  example: "Exemple : {example}",
  condition: "Condition",
  expression: "Expression",
} satisfies Translation<typeof workflowsConditionBuilderMessages>;
