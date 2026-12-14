import type { Translation } from "@/i18n/i18n";
import type { workflowsDataPathsMessages } from "@/i18n/messages/workflows-data-paths";

export default {
  empty: "vide",
  listOf: "liste de {count}",
  oneOf: "l'un de {values}",
  eachOf: "{item} (chacun de {step})",
} satisfies Translation<typeof workflowsDataPathsMessages>;
