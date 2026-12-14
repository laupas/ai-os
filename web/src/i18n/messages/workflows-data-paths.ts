import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-data-paths.ts. */
export const workflowsDataPathsMessages = defineMessages("workflows-data-paths", {
  empty: "empty",
  listOf: "list of {count}",
  oneOf: "one of {values}",
  eachOf: "{item} (each of {step})",
});
