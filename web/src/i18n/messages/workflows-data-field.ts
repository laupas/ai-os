import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-data-field.ts. */
export const workflowsDataFieldMessages = defineMessages("workflows-data-field", {
  collapse: "Collapse",
  expand: "Expand",
  insertTitle: "Insert a value from the inputs or an earlier step",
  data: "data",
  pickHint: "Click a value to insert it. Values come from tests and the last run.",
});
