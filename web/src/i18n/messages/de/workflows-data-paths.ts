import type { Translation } from "@/i18n/i18n";
import type { workflowsDataPathsMessages } from "@/i18n/messages/workflows-data-paths";

export default {
  empty: "leer",
  listOf: "Liste mit {count}",
  oneOf: "eines von {values}",
  eachOf: "{item} (jedes von {step})",
} satisfies Translation<typeof workflowsDataPathsMessages>;
