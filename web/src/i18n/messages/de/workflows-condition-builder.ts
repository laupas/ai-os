import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionBuilderMessages } from "@/i18n/messages/workflows-condition-builder";

export default {
  expressionHint: "Ein Ausdruck; bei true läuft dann, bei false sonst.",
  builder: "Baukasten",
  and: "und",
  or: "oder",
  leftPlaceholder: "einen Wert wählen, z. B. steps.agent.output",
  choose: "wählen…",
  value: "Wert",
  example: "Beispiel: {example}",
  condition: "Bedingung",
  expression: "Ausdruck",
} satisfies Translation<typeof workflowsConditionBuilderMessages>;
