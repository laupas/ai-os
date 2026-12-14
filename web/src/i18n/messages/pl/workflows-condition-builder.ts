import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionBuilderMessages } from "@/i18n/messages/workflows-condition-builder";

export default {
  expressionHint: "Wyrażenie; true uruchamia „wtedy”, false uruchamia „inaczej”.",
  builder: "Kreator",
  and: "i",
  or: "lub",
  leftPlaceholder: "wybierz wartość, np. steps.agent.output",
  choose: "wybierz…",
  value: "wartość",
  example: "Przykład: {example}",
  condition: "Warunek",
  expression: "Wyrażenie",
} satisfies Translation<typeof workflowsConditionBuilderMessages>;
