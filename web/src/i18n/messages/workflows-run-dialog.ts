import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/workflows-run-dialog.ts. */
export const workflowsRunDialogMessages = defineMessages("workflows-run-dialog", {
  started: "Started.",
  title: "Run {workflow}",
  description: "It runs as you, with your rights; questions reach you on your chat channels.",
  noInputs: "It takes no inputs.",
  run: "Run",
});
