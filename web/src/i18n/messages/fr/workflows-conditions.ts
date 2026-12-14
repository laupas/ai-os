import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionsMessages } from "@/i18n/messages/workflows-conditions";

export default {
  eq: "est",
  ne: "n'est pas",
  contains: "contient",
  gt: "est supérieur à",
  lt: "est inférieur à",
  ge: "est au moins",
  le: "est au plus",
  empty: "est vide",
  set: "n'est pas vide",
} satisfies Translation<typeof workflowsConditionsMessages>;
