import type { Translation } from "@/i18n/i18n";
import type { workflowsDataPathsMessages } from "@/i18n/messages/workflows-data-paths";

export default {
  empty: "vuoto",
  listOf: "lista di {count}",
  oneOf: "uno tra {values}",
  eachOf: "{item} (ognuno di {step})",
} satisfies Translation<typeof workflowsDataPathsMessages>;
