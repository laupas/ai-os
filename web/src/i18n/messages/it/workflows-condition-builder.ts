import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionBuilderMessages } from "@/i18n/messages/workflows-condition-builder";

export default {
  expressionHint: "Un'espressione; con true si esegue allora, con false altrimenti.",
  builder: "Costruttore",
  and: "e",
  or: "o",
  leftPlaceholder: "scegli un valore, ad es. steps.agent.output",
  choose: "scegli…",
  value: "valore",
  example: "Esempio: {example}",
  condition: "Condizione",
  expression: "Espressione",
} satisfies Translation<typeof workflowsConditionBuilderMessages>;
