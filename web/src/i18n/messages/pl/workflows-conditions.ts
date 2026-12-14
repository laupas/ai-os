import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionsMessages } from "@/i18n/messages/workflows-conditions";

export default {
  eq: "jest",
  ne: "nie jest",
  contains: "zawiera",
  gt: "jest większe niż",
  lt: "jest mniejsze niż",
  ge: "jest co najmniej",
  le: "jest co najwyżej",
  empty: "jest puste",
  set: "nie jest puste",
} satisfies Translation<typeof workflowsConditionsMessages>;
