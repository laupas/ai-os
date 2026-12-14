import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-conditions.ts. */
export const workflowsConditionsMessages = defineMessages("workflows-conditions", {
  eq: "is",
  ne: "is not",
  contains: "contains",
  gt: "is more than",
  lt: "is less than",
  ge: "is at least",
  le: "is at most",
  empty: "is empty",
  set: "is not empty",
});
