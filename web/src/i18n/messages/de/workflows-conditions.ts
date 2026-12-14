import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionsMessages } from "@/i18n/messages/workflows-conditions";

export default {
  eq: "ist",
  ne: "ist nicht",
  contains: "enthält",
  gt: "ist mehr als",
  lt: "ist weniger als",
  ge: "ist mindestens",
  le: "ist höchstens",
  empty: "ist leer",
  set: "ist nicht leer",
} satisfies Translation<typeof workflowsConditionsMessages>;
