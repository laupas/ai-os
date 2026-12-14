import type { Translation } from "@/i18n/i18n";
import type { workflowsDataPathsMessages } from "@/i18n/messages/workflows-data-paths";

export default {
  empty: "puste",
  listOf: "lista ({count})",
  oneOf: "jedno z: {values}",
  eachOf: "{item} (każdy z {step})",
} satisfies Translation<typeof workflowsDataPathsMessages>;
