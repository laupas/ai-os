import type { Translation } from "@/i18n/i18n";
import type { workflowsConditionsMessages } from "@/i18n/messages/workflows-conditions";

export default {
  eq: "è",
  ne: "non è",
  contains: "contiene",
  gt: "è più di",
  lt: "è meno di",
  ge: "è almeno",
  le: "è al massimo",
  empty: "è vuoto",
  set: "non è vuoto",
} satisfies Translation<typeof workflowsConditionsMessages>;
