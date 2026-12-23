import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/aios-tool-groups.ts. */
export const aiosToolGroupsMessages = defineMessages("aios-tool-groups", {
  searchLabel: "Search conversations",
  searchHint: "Search the current user's earlier conversations.",
  askLabel: "Ask the user",
  askHint: "Put a question with choices to the user and wait for the answer.",
  sendLabel: "Send messages",
  sendHint: "Message people on a channel, or call a webhook. May ask for approval first.",
  goalsLabel: "Goals",
  goalsHint: "Keep track of goals across conversations and record progress. Making or ending one is confirmed by the user.",
  artifactsLabel: "Create artifacts",
  artifactsHint: "Make a file, page or Excel workbook the user can open.",
  codeLabel: "Run Python",
  codeHint: "Run a Python script in a sandbox on connector data, for exact sums and formatted Excel workbooks. No network, no access to ai-os.",
  imagesLabel: "Create images",
  imagesHint: "Draw pictures with the image service from Settings → Images, or change one of the chat's pictures. Each picture costs money.",
  logsLabel: "Read logs",
  logsHint: "Read ai-os's own log.",
  waitLabel: "Wait",
  waitHint: "Pause for up to 10 minutes, then carry on, e.g. to check again on a job.",
  configLabel: "Change configuration",
  configHint: "List and read agents, skills, triggers and the like; a change always asks an administrator.",
  otherLabel: "Other",
  someOf: "({on} of {total})",
});
